"""Keep window status and input responsive while child-session WGC waits for a frame."""
from __future__ import annotations

from functools import wraps
import socket
import threading
import time
import weakref

from ok import Logger

from src.ui_patch_guard import (
    CHILD_SESSION_CAPTURE_REQUIREMENTS,
    CHILD_SESSION_CAPTURE_SIGNATURES,
    CHILD_SESSION_WINDOW_REQUIREMENTS,
    CHILD_SESSION_WINDOW_SIGNATURES,
    guard_ui_patch,
)

logger = Logger.get_logger(__name__)

# The stock ChildSessionWindow.info() performs a synchronous window_info RPC
# on the calling thread (1 s TTL).  ok-spa's focus-pause probe runs on the Qt
# main thread every 100 ms; once the agent is gone (for example the user
# signed the child session out) the stale agent file still points at a dead
# port, so each RPC blocks in socket.create_connection(timeout=3) - and the
# shared AgentClient lock may also be held by the background agent watcher.
# The UI thread must never wait on that RPC, so it reads a snapshot published
# by a daemon refresher instead.  Explicit refreshes and background threads
# keep using the stock synchronous path.
WINDOW_REFRESH_INTERVAL = 0.5
WINDOW_SNAPSHOT_STALE_AFTER = 5.0


def _on_main_thread() -> bool:
    return threading.get_ident() == threading.main_thread().ident


def _start_window_refresher(window) -> None:
    stop_event = threading.Event()
    window._ok_spa_window_refresh_stop = stop_event
    reference = weakref.ref(window)

    def loop():
        while not stop_event.wait(WINDOW_REFRESH_INTERVAL):
            target = reference()
            if target is None:
                return
            try:
                target.info(refresh=True)
            except Exception as exc:
                logger.debug(f"child session window refresh failed: {exc}")
            finally:
                del target

    thread = threading.Thread(target=loop, name="child-session-window-refresh", daemon=True)
    window._ok_spa_window_refresh_thread = thread
    thread.start()


def install_child_session_window(window_class=None) -> bool:
    """Keep main-thread window state non-blocking while the agent is away."""
    if not guard_ui_patch(
        "child session window",
        CHILD_SESSION_WINDOW_REQUIREMENTS,
        CHILD_SESSION_WINDOW_SIGNATURES,
    ):
        return False
    if window_class is None:
        from ok.device.capture_methods.child_session import ChildSessionWindow
        window_class = ChildSessionWindow
    if getattr(window_class, "_ok_spa_window_snapshot", False):
        return True

    original_init = window_class.__init__
    original_info = window_class.info
    original_stop = window_class.stop

    @wraps(original_init)
    def init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        self._ok_spa_info_snapshot = None
        _start_window_refresher(self)

    @wraps(original_info)
    def info(self, refresh=False):
        if refresh or not _on_main_thread():
            result = original_info(self, refresh=refresh)
            self._ok_spa_info_snapshot = (result, time.monotonic())
            return result
        snapshot = getattr(self, "_ok_spa_info_snapshot", None)
        if snapshot is None:
            # First read on the UI thread (a window built before the patch
            # was installed): behave exactly like the stock call once.
            result = original_info(self, refresh=False)
            self._ok_spa_info_snapshot = (result, time.monotonic())
            return result
        result, published_at = snapshot
        if time.monotonic() - published_at > WINDOW_SNAPSHOT_STALE_AFTER:
            # The refresher stopped answering; treat the window as unknown so
            # automation pauses instead of trusting a stale foreground flag.
            return {}
        return result

    @wraps(original_stop)
    def stop(self):
        stop_event = getattr(self, "_ok_spa_window_refresh_stop", None)
        if stop_event is not None:
            stop_event.set()
        return original_stop(self)

    window_class.__init__ = init
    window_class.info = info
    window_class.stop = stop
    window_class._ok_spa_window_snapshot = True
    return True


def install_child_session_capture(capture_class=None) -> bool:
    """Use a separate agent connection for frames, preserving capture.client for input."""
    if not guard_ui_patch(
        "child session capture",
        CHILD_SESSION_CAPTURE_REQUIREMENTS,
        CHILD_SESSION_CAPTURE_SIGNATURES,
    ):
        return False
    install_child_session_window()
    from ok.child_session.client import AgentClient
    from ok.child_session.protocol import AgentError
    if capture_class is None:
        from ok.device.capture_methods.child_session import ChildSessionCaptureMethod
        capture_class = ChildSessionCaptureMethod
    if getattr(capture_class, "_ok_spa_split_frames", False):
        return True

    class FrameClient(AgentClient):
        """A single capture's connection. AgentClient.close is a reusable reset,
        called internally even during a successful first connection.
        """

        def __init__(self, project_dir):
            super().__init__(project_dir)
            self.retired = threading.Event()

        def _check_open(self):
            if self.retired.is_set():
                raise AgentError("child session capture closed")

        def request(self, cmd, **kwargs):
            self._check_open()
            try:
                return super().request(cmd, **kwargs)
            finally:
                # Check *after* request releases its RLock. Either shutdown
                # can acquire it, or this worker observes retirement here.
                if self.retired.is_set():
                    self.close()

        def _connect(self):
            # Upstream calls this under its request lock on every attempt,
            # including queued requests and the retry after a broken read.
            self._check_open()
            super()._connect()
            self._check_open()  # shutdown during the handshake

        def agent_info(self):
            info = super().agent_info()
            # The agent file read can overlap shutdown before a reconnect.
            self._check_open()
            return info

        def shutdown(self):
            self.retired.set()
            if self._lock.acquire(blocking=False):
                try:
                    self.close()
                finally:
                    self._lock.release()
            else:
                # Signal the peer without taking the request lock. On Windows
                # a pending read may still need a reply, peer EOF or timeout.
                # The worker owns final socket/reader cleanup.
                sock = self._sock
                if sock is not None:
                    try:
                        sock.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass  # the request already released the socket

    original_init = capture_class.__init__
    original_frame = capture_class.do_get_frame
    original_close = capture_class.close

    @wraps(original_init)
    def init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        # AgentClient holds one lock over a whole request/response. A WGC
        # timeout on that lock also stalls the UI's window_info request.
        # The agent serves connections independently and serializes WGC itself.
        self._ok_spa_frames = FrameClient(self.client.project_dir)
        self._ok_spa_empty_frames = 0

    @wraps(original_frame)
    def do_get_frame(self):
        if not hasattr(self, "_ok_spa_frames"):  # constructed before installation
            return original_frame(self)
        client = self._ok_spa_frames
        if client is None or client.retired.is_set():
            return None
        try:
            frame = client.frame()
        except AgentError as exc:
            logger.debug(f"child session frame failed: {exc}")
            frame = None
        if client.retired.is_set():
            return None  # discard a late reply from the previous capture
        self._ok_spa_empty_frames = self._ok_spa_empty_frames + 1 if frame is None else 0
        return frame

    @wraps(original_close)
    def close(self):
        client = getattr(self, "_ok_spa_frames", None)
        if client is not None:
            client.shutdown()
        self._ok_spa_frames = None
        return original_close(self)

    capture_class.__init__ = init
    capture_class.do_get_frame = do_get_frame
    capture_class.close = close
    capture_class._ok_spa_split_frames = True
    return True
