import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import numpy as np

from src.connection import ConnectionMonitor
from src.tasks import diagnostics as diag


class TestRecovery(unittest.TestCase):
    def setUp(self):
        self.executor = Mock(exclusive_owner=None, paused=True)
        self.executor.exit_event.is_set.return_value = False
        self.manager = self.executor.device_manager
        self.window = self.manager.hwnd_window
        self.window.is_child_session = False
        self.window.visible = True
        self.window.hwnd = 12
        self.manager.get_preferred_device.return_value = {'real_hwnd': 12}
        self.manager.capture_method.connected.return_value = True
        self.monitor = ConnectionMonitor(self.executor, Mock(starting=False))

    @patch('src.connection.record_event')
    def test_rebind_after_restart(self, event):
        self.monitor.tick()
        self.window.hwnd = 0
        self.monitor.tick()
        self.monitor.tick()
        self.manager.refresh.assert_not_called()
        self.window.hwnd = 15
        self.monitor.tick()
        self.monitor.tick()
        self.manager.refresh.assert_called_once()
        self.manager.get_preferred_device.return_value = {'real_hwnd': 15}
        self.monitor.tick()
        self.assertEqual([c.args[1] for c in event.call_args_list], ['connected', 'lost', 'retry', 'recovered'])
        self.assertTrue(self.executor.paused)
        self.executor.start.assert_not_called()

    @patch('src.connection.record_event')
    def test_skip_exclusive_and_hidden(self, event):
        self.manager.capture_method.connected.return_value = False
        self.executor.exclusive_owner = 'mcp'
        self.monitor.tick()
        self.executor.exclusive_owner = None
        self.window.visible = False
        self.monitor.tick()
        self.manager.refresh.assert_not_called()

    @patch('src.connection.record_event')
    @patch('src.connection.time.monotonic', side_effect=[0, 1, 2, 5, 6])
    def test_capture_retry_backoff(self, clock, event):
        self.manager.capture_method.connected.side_effect = RuntimeError()
        for _ in range(5):
            self.monitor.tick()
        self.assertEqual(self.manager.refresh.call_count, 3)


class ScreenReadTask:
    config = {}


class TestDiagnostics(unittest.TestCase):
    def setUp(self):
        self.task = ScreenReadTask()
        self.task.executor = Mock()
        self.task.executor.nullable_frame.return_value = np.zeros((20, 20, 3), dtype=np.uint8)
        self.task.ocr = Mock(return_value=[])
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(diag, 'FOLDER', self.folder))
        self.enterContext(patch.object(diag, '_last', {}))
        self.event = self.enterContext(patch.object(diag, 'record_event'))

    def test_empty_and_rate_limit(self):
        diag.read_text(self.task)
        self.event.assert_not_called()
        for _ in range(2):
            diag.read_text(self.task, expect_text=True)
        self.task.executor.nullable_frame.assert_called_once()
        self.assertEqual(len(list(self.folder.glob('*.jpg'))), 1)

    def test_preserves_ocr_error_and_opt_out(self):
        self.task.config = {'Save Screenshot': False}
        self.task.ocr.side_effect = ValueError('OCR')
        with self.assertRaisesRegex(ValueError, 'OCR'):
            diag.read_text(self.task)
        self.event.assert_called_once_with('ScreenReadTask', 'ocr_error', image=None)

    def test_rotation_preserves_other_images(self):
        (self.folder / 'personal.jpg').touch()
        with patch.object(diag, 'LIMIT', 1), patch.object(diag.time, 'monotonic', side_effect=[0, 61]):
            for _ in range(2):
                diag.read_text(self.task, expect_text=True)
        self.assertTrue((self.folder / 'personal.jpg').exists())
        self.assertEqual(len(list(self.folder.glob('ocr-*.jpg'))), 1)
