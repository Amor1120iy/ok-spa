"""Keep window status and input responsive while child-session WGC waits for a frame."""
from __future__ import annotations

from functools import wraps

from ok import Logger

from src.ui_patch_guard import CHILD_SESSION_CAPTURE_REQUIREMENTS, guard_ui_patch

logger = Logger.get_logger(__name__)


def install_child_session_capture(capture_class=None) -> bool:
    """Use a separate agent connection for frames, preserving capture.client for input."""
    if not guard_ui_patch("child session capture", CHILD_SESSION_CAPTURE_REQUIREMENTS):
        return False
    from ok.child_session.client import AgentClient
    from ok.child_session.protocol import AgentError
    if capture_class is None:
        from ok.device.capture_methods.child_session import ChildSessionCaptureMethod
        capture_class = ChildSessionCaptureMethod
    if getattr(capture_class, "_ok_spa_split_frames", False):
        return True

    original_init = capture_class.__init__
    original_frame = capture_class.do_get_frame
    original_close = capture_class.close

    @wraps(original_init)
    def init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        # AgentClient holds one lock over a whole request/response. A WGC
        # timeout on that lock also stalls the UI's window_info request.
        # The agent serves connections independently and serializes WGC itself.
        self._ok_spa_frames = AgentClient(self.client.project_dir)
        self._ok_spa_empty_frames = 0

    @wraps(original_frame)
    def do_get_frame(self):
        if not hasattr(self, "_ok_spa_frames"):  # constructed before installation
            return original_frame(self)
        client = self._ok_spa_frames
        if client is None:  # closed
            return None
        try:
            frame = client.frame()
        except AgentError as exc:
            logger.debug(f"child session frame failed: {exc}")
            frame = None
        self._ok_spa_empty_frames = self._ok_spa_empty_frames + 1 if frame is None else 0
        return frame

    @wraps(original_close)
    def close(self):
        client = getattr(self, "_ok_spa_frames", None)
        self._ok_spa_frames = None
        if client is not None:
            client.close()
        return original_close(self)

    capture_class.__init__ = init
    capture_class.do_get_frame = do_get_frame
    capture_class.close = close
    capture_class._ok_spa_split_frames = True
    return True
