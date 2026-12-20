"""Exercise the upstream capture API without starting Windows sessions or using sockets."""
import threading
import unittest
from unittest.mock import Mock, patch

from ok.child_session.protocol import AgentError
from ok.device.capture_methods.child_session import ChildSessionCaptureMethod, ChildSessionWindow

from src.child_session_capture import install_child_session_capture


class TestChildSessionCapture(unittest.TestCase):
    def setUp(self):
        class Capture(ChildSessionCaptureMethod):
            pass

        self.control = Mock(project_dir="test-project")
        self.control.call.return_value = {"exists": True}
        self.frames = Mock()
        self.exit_event = threading.Event()
        window = ChildSessionWindow(self.control, self.exit_event)
        with patch("ok.child_session.client.AgentClient", return_value=self.frames) as factory:
            self.assertTrue(install_child_session_capture(Capture))
            self.assertTrue(install_child_session_capture(Capture))
            self.capture = Capture(self.control, window, self.exit_event)
            factory.assert_called_once_with("test-project")
        self.addCleanup(self.capture.close)

    def test_window_status_does_not_queue_behind_a_frame(self):
        started, release = threading.Event(), threading.Event()

        def blocked_frame():
            started.set()
            release.wait(5)

        self.frames.frame.side_effect = blocked_frame
        worker = threading.Thread(target=self.capture.do_get_frame)
        worker.start()
        try:
            self.assertTrue(started.wait(2))
            self.assertTrue(self.capture.connected())
            self.control.call.assert_called_once_with("window_info")
            self.assertIs(self.capture.client, self.control)
            self.control.frame.assert_not_called()
            self.assertTrue(worker.is_alive())
        finally:
            release.set()
            worker.join(5)

    def test_no_stale_frame_and_only_frame_client_closed(self):
        first, fresh = object(), object()
        self.frames.frame.side_effect = [first, None, AgentError("offline"), fresh]
        self.assertIs(self.capture.do_get_frame(), first)
        self.assertIsNone(self.capture.do_get_frame())
        self.assertIsNone(self.capture.do_get_frame())
        self.assertEqual(self.capture._ok_spa_empty_frames, 2)
        self.assertIs(self.capture.do_get_frame(), fresh)
        self.assertEqual(self.capture._ok_spa_empty_frames, 0)
        self.capture.close()
        self.capture.close()
        self.assertIsNone(self.capture.do_get_frame())
        self.frames.close.assert_called_once_with()
        self.control.close.assert_not_called()
