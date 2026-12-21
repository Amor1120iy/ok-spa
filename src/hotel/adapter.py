"""Foreground session adapter for the Hilbert Hotel task."""
from __future__ import annotations

from src.foreground_session import ForegroundSession
from src.frame_geometry import FrameGeometryError, client_area, resize_reference


class HotelSession(ForegroundSession):
    """A 16:9 foreground-only session with explicit key down/up tracking."""

    STOPPED_MESSAGE = "任务已停止"
    NOT_FOREGROUND_MESSAGE = "游戏不在前台或任务已暂停，已停止"
    SCREENSHOT_PREFIX = "hotel"
    CLICK_DOWN_TIME = 0.045
    CLICK_AFTER_SLEEP = 0.08

    def __init__(self, task):
        super().__init__(task)
        self._down_keys: set[str] = set()

    @staticmethod
    def _normalize_frame(frame):
        try:
            return resize_reference(client_area(frame))
        except FrameGeometryError as exc:
            raise RuntimeError(f"游戏画面不是 16:9，未继续旅馆操作：{exc}") from exc

    def key_down(self, name):
        self._ensure_running()
        self.task.send_key_down(name)
        self._down_keys.add(str(name).strip().lower())

    def key_up(self, name):
        # Release must work even after focus loss, pause or cancellation; the
        # key was already pressed and leaving it held would affect the user.
        normalized = str(name).strip().lower()
        try:
            self.task.send_key_up(name)
        finally:
            self._down_keys.discard(normalized)

    def release_held(self):
        for name in list(self._down_keys):
            try:
                self.key_up(name)
            except Exception:
                pass

    def close(self):
        self.release_held()
