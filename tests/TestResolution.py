import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from src.config import config
from src.resolution import install_resolution_check


class TestResolution(unittest.TestCase):
    def setUp(self):
        self.controller = SimpleNamespace(config=config, tr=str, try_capture_a_frame=Mock(return_value=None))
        install_resolution_check(self.controller)

    def test_supported_modes_use_actual_frame(self):
        self.assertIsNone(config.get('supported_resolution', {}).get('ratio'))
        for w, h in [(1280, 720), (1366, 768), (1920, 1080), (1280, 800), (2304, 1440)]:
            with self.subTest(size=(w, h)):
                self.assertIsNone(self.controller.check_resolution(frame=SimpleNamespace(shape=(h, w, 3))))
        self.controller.try_capture_a_frame.assert_not_called()

    def test_rejects_wrong_ratio_and_each_minimum(self):
        for w, h in [(0, 0), (1279, 720), (1280, 719), (1280, 799), (1600, 1200), (2560, 1080)]:
            with self.subTest(size=(w, h)):
                error = self.controller.check_resolution(frame=SimpleNamespace(shape=(h, w, 3)))
                self.assertIn(f'{w}x{h}', error)
                self.assertIn('16:9 ≥ 1280x720', error)
                self.assertIn('16:10 ≥ 1280x800', error)

    def test_missing_frame_fails_closed(self):
        self.assertIn('Capture failed', self.controller.check_resolution())
        self.controller.try_capture_a_frame.assert_called_once_with()

    def test_missing_frame_capture_helper_degrades_to_no_error(self):
        controller = SimpleNamespace(config=config, tr=str)
        install_resolution_check(controller)
        self.assertIsNone(controller.check_resolution())
