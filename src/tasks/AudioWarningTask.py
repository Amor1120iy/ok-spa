import queue
import time

from src.audio_warning import AudioWarningMonitor
from src.windup_audio import WindupMatcher
from src.tasks.GameTriggerTask import GameTriggerTask
from src.tasks.foreground import ForegroundGuard


GAME_PROCESS_NAME = "SilverPalaceClient-Win64-Shipping.exe"


class AudioWarningTask(ForegroundGuard, GameTriggerTask):
    """Shadow-mode listener for the yellow attack warning sound.

    It only records detections in the task log/status; it never sends input.
    Live capture uses per-process WASAPI loopback, so other apps' audio does
    not reach the detector.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "Audio Warning"
        self.description = (
            "Listens to game audio for the yellow attack warning cue and logs it. "
            "Shadow mode only: no keys or clicks are sent."
        )
        self.trigger_branch = "Combat Assist"
        self.trigger_interval = 0.1
        self.default_config.update({
            "_enabled": False,
            "Match Threshold": 0.8,
            "Cooldown (s)": 0.6,
            "Process Name": GAME_PROCESS_NAME,
        })
        self.config_description.update({
            "Match Threshold": "Minimum audio match score (0-1). Default 0.8.",
            "Cooldown (s)": "Minimum seconds between two logged warning detections.",
            "Process Name": "Audio is captured only from this game process and its children.",
        })
        self._monitor = None
        self._monitor_process = None
        self._next_monitor_start = 0.0
        self._detections = 0

    def validate_config(self, key, value):
        if key == "Match Threshold":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return "Match Threshold must be a number between 0 and 1."
            if not 0 <= value <= 1:
                return "Match Threshold must be between 0 and 1."
            return None
        if key == "Cooldown (s)":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return "Cooldown must be a number between 0 and 10 seconds."
            if not 0 <= value <= 10:
                return "Cooldown must be between 0 and 10 seconds."
            return None
        if key == "Process Name":
            if not isinstance(value, str) or not value.strip():
                return "Process Name must be a non-empty string."
            return None
        return None

    def _create_monitor(self, process_name):
        from src.audio_capture import ProcessLoopbackSource

        matcher = WindupMatcher.load()
        source = ProcessLoopbackSource(process_name, include_process_tree=True)
        return AudioWarningMonitor(source, matcher)

    def _stop_monitor(self):
        monitor = self._monitor
        self._monitor = None
        self._monitor_process = None
        if monitor is not None:
            try:
                monitor.stop()
            except Exception:
                pass

    def _start_monitor(self, process_name, threshold, cooldown):
        monitor = self._create_monitor(process_name)
        monitor.threshold = threshold
        monitor.cooldown = cooldown
        monitor.start()
        self._monitor = monitor
        self._monitor_process = process_name
        self.log_info(
            f"Audio warning listener started for {process_name} (windup-v2, shadow mode, threshold={threshold:.2f}).",
            notify=False,
        )

    def _maintain_monitor(self, process_name, threshold, cooldown):
        monitor = self._monitor
        if monitor is not None and self._monitor_process != process_name:
            self._stop_monitor()
            monitor = None
        if monitor is not None and not monitor.is_alive():
            error = monitor.error
            self._stop_monitor()
            self._next_monitor_start = time.monotonic() + 5.0
            self.log_info(f"Audio warning listener stopped: {error}", notify=False)
            return
        if monitor is None:
            if time.monotonic() < self._next_monitor_start:
                return
            try:
                self._start_monitor(process_name, threshold, cooldown)
            except Exception as exc:
                self._next_monitor_start = time.monotonic() + 5.0
                self.log_info(f"Audio warning listener unavailable: {exc}", notify=False)
            return
        monitor.threshold = threshold
        monitor.cooldown = cooldown

    def run(self):
        process_name = str(self.config.get("Process Name", GAME_PROCESS_NAME)).strip()
        threshold = float(self.config.get("Match Threshold", 0.8))
        cooldown = float(self.config.get("Cooldown (s)", 0.6))
        self._maintain_monitor(process_name, threshold, cooldown)
        monitor = self._monitor
        if monitor is None:
            return False

        events = []
        while len(events) < 20:
            try:
                events.append(monitor.events.get_nowait())
            except queue.Empty:
                break
        if not events or not self._is_foreground():
            return False

        latest = max(events, key=lambda event: event.time)
        self._detections += len(events)
        self.info_set("Last Warning", f"{latest.score:.2f}")
        self.info_set("Detections", self._detections)
        self.log_info(
            f"Audio warning detected (score={latest.score:.2f}); windup-v2 at {latest.time:.3f}s; shadow mode, no input sent.",
            notify=True,
        )
        return True

    def disable(self):
        super().disable()
        self._stop_monitor()

    def enable(self):
        super().enable()
        self._next_monitor_start = 0.0

    def on_destroy(self):
        self._stop_monitor()
        super().on_destroy()
