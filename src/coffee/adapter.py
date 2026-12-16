"""ok-script adapter for the Coffee Workshop state machine.

The original desktop script (Gloaming02/silverpalace-auto, MIT) drove Win32
capture and input directly.  This adapter supplies the same foreground-only
behaviour through ok-script's task frame/OCR/input APIs; the state machine and
the calibrated 1920x1080 vision code live in ``engine.py`` and ``vision.py``.
"""
from __future__ import annotations

import re
import time

import cv2

from .engine import CoffeeExit

REF_WIDTH = 1920
REF_HEIGHT = 1080
_UID_RE = re.compile(r"(?i)UID\s*[:：]?\s*\d+")


def reference_frame(frame):
    """Return a BGR 1920x1080 frame, or raise CoffeeExit for unusable input."""
    if frame is None:
        raise CoffeeExit("未捕获到游戏画面，已停止")
    # Some ok-script capture paths include the Windows title bar.  The estate
    # reader handles the same observed 1924x1134 shape the same way.
    if getattr(frame, "shape", None) is not None and frame.shape[:2] == (1134, 1924):
        frame = frame[52:1132, ...]
    if getattr(frame, "shape", None) is None or len(frame.shape) < 2:
        raise CoffeeExit("游戏画面格式无效，已停止")
    height, width = frame.shape[:2]
    if width <= 0 or height <= 0 or abs(width / height - 16 / 9) > 0.015:
        raise CoffeeExit("请将游戏客户区设为 16:9（咖啡工坊按 1920×1080 标定），已停止")
    if width == REF_WIDTH and height == REF_HEIGHT:
        return frame
    return cv2.resize(frame, (REF_WIDTH, REF_HEIGHT), interpolation=cv2.INTER_LINEAR)


def redact_uid(message: str) -> str:
    return _UID_RE.sub("UID:****", message)


class CoffeeSession:
    """Foreground-only session backed by a running ``BaseTask``."""

    def __init__(self, task):
        self.task = task

    def _ensure_running(self):
        if self.task.exit_is_set():
            raise CoffeeExit("任务已停止")
        if not self.task._is_foreground():
            raise CoffeeExit("游戏失去焦点或任务已暂停，已停止")

    def screen(self):
        self._ensure_running()
        frame = self.task.next_frame()
        if frame is None:
            if self.task.exit_is_set():
                raise CoffeeExit("任务已停止")
            raise CoffeeExit("未捕获到游戏画面，已停止")
        return reference_frame(frame)

    def click(self, x, y):
        self._ensure_running()
        # The reference holds the button for 0.045 s and sleeps 0.08 s after
        # releasing it.  Coordinates are in the calibrated 1920x1080 frame.
        self.task.click_relative(
            x / REF_WIDTH,
            y / REF_HEIGHT,
            down_time=0.045,
            after_sleep=0.08,
        )
        self._ensure_running()

    def park_cursor(self):
        """Best-effort move to the reference's neutral (70%, 78%) position."""
        try:
            self._ensure_running()
            self.task.move_relative(0.70, 0.78)
        except CoffeeExit:
            raise
        except Exception:
            # Parking the cursor is cosmetic for tile selection; the click has
            # already happened and the engine still performs the 0.115 s wait.
            pass

    def key_down(self, name):
        self._ensure_running()
        self.task.send_key_down(name)

    def key_up(self, name):
        self.task.send_key_up(name)

    def press(self, name):
        self._ensure_running()
        self.task.send_key(name, down_time=0.05, after_sleep=0.08)
        self._ensure_running()

    @staticmethod
    def sleep(seconds):
        time.sleep(max(0.0, float(seconds)))

    @staticmethod
    def now():
        return time.monotonic()

    def log(self, *args):
        self.task.log_info(redact_uid(" ".join(map(str, args))))

    def save(self, frame, tag):
        safe = re.sub(r"[^0-9A-Za-z_-]+", "_", str(tag))[:48] or "state"
        try:
            self.task.screenshot(name=f"coffee_{safe}", frame=frame)
        except Exception:
            pass

    def on_exit(self, message):
        """Called by the engine once with its final user-facing reason."""
        self.task.info_set("Coffee Reason", message)
