"""Observe ok-script's window tracker; refresh stale desktop bindings asynchronously."""
import time

from src.event_log import record_event


class ConnectionMonitor:
    def __init__(self, executor, controller):
        self.executor = executor
        self.controller = controller
        self.bound = 0
        self.seen = False
        self.target = None
        self.retry_at = 0
        self.delay = 2

    def tick(self):
        executor = self.executor
        if executor.exit_event.is_set() or executor.exclusive_owner is not None or self.controller.starting:
            return
        manager = executor.device_manager
        window = manager.hwnd_window
        if getattr(window, 'is_child_session', False):
            return
        hwnd = getattr(window, 'hwnd', 0) or 0
        device = manager.get_preferred_device() or {}
        if device.get('device', 'windows') != 'windows':
            return
        if hwnd != self.target:
            self.target = hwnd
            self.retry_at = 0
            self.delay = 2
        capture = manager.capture_method
        try:
            ready = hwnd and device.get('real_hwnd') == hwnd and capture and capture.connected()
        except Exception:
            ready = False
        if self.bound and (self.bound != hwnd or not ready):
            self.bound = 0
            record_event('connection', 'lost')
        if ready:
            if not self.bound:
                record_event('connection', 'recovered' if self.seen else 'connected')
                self.bound = hwnd
                self.seen = True
            self.delay = 2
            self.retry_at = 0
            return
        # The framework already polls for windows. Avoid resetting capture while minimized.
        if window is not None and (not hwnd or not window.visible):
            return
        now = time.monotonic()
        if now >= self.retry_at:
            self.retry_at = now + self.delay
            self.delay = min(30, self.delay * 2)
            record_event('connection', 'retry')
            manager.refresh()
