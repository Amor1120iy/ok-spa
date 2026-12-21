import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import cv2
import numpy as np
from ok.feature.FeatureSet import FeatureSet

from src import child_login as child


class TestChildLogin(unittest.TestCase):
    def setUp(self):
        self.executor = Mock(trigger_tasks=[])
        self.manager = Mock()
        self.window = self.manager.hwnd_window
        self.window.capture_target_signature = (17, 1920, 1080)
        self.window.is_foreground.return_value = True
        self.executor.method.width, self.executor.method.height = 1920, 1080
        self.click = self.executor.interaction.click
        self.executor.feature_set.find_feature.return_value = []

    @staticmethod
    def scene(*keys, tick=0):
        image = np.zeros((720, 1280, 3), np.uint8)
        bank = child.RewardsReader().tpl.bank
        for key in keys:
            template = bank[key]
            x, y = map(int, bank['xy_' + key])
            h, w = template.shape
            image[y:y+h, x:x+w] = template[:, :, None]
        image[315:345, 530:600] = tick
        return image

    def run_frames(self, frames, fresh=True, change=None):
        clock = [0]

        def frame(**kwargs):
            if change:
                change()
            return frames.pop(0) if frames else None

        self.executor.method.get_frame.side_effect = frame
        with patch.object(child.login, '_can_click', return_value=True):
            return child.confirm_login(self.executor, None, self.manager, fresh=fresh, timeout=10,
                                       clock=lambda: clock[0], sleep=lambda _: clock.__setitem__(0, clock[0]+1))

    def test_title_load_world_menu(self):
        root = Path(__file__).resolve().parents[1]
        self.executor.feature_set = FeatureSet(False, None, .002, .002, default_threshold=.8,
                                               template_folder=str(root / 'assets/templates'))
        title = cv2.imread(str(root / 'tests/images/login_screen.png'))
        self.assertEqual(title.shape[:2], (1080, 1920))
        frames = [title, self.scene(tick=61), self.scene(tick=72),
                  self.scene('mini_alt', 'mini_h', 'mini_tab'),
                  self.scene('menu_pass'), self.scene('menu_pass', tick=1)]
        self.assertIsNone(self.run_frames(frames, False))
        self.assertEqual(frames, [])
        self.click.assert_called_once()

    def test_stale_or_nonconsecutive(self):
        world = self.scene('mini_h', 'mini_tab')
        self.assertIn('超时', self.run_frames([world, world.copy(), None, self.scene('mini_h', 'mini_tab', tick=2)]))
        self.assertIsNone(self.run_frames([world, self.scene('mini_h', 'mini_tab', tick=1)]))

    def test_retry_bound(self):
        self.executor.feature_set.find_feature.return_value = [Mock(confidence=.99)]
        self.assertIn('超时', self.run_frames([self.scene(tick=i) for i in range(10)]))
        self.assertEqual(2, self.click.call_count)

    def test_switch_and_missing(self):
        self.assertIn('没有有效画面', self.run_frames([]))
        self.assertIn('切换', self.run_frames([self.scene()], change=lambda: setattr(
            self.manager.uses_child_session, 'return_value', False)))
        self.click.assert_not_called()

    def test_target_lost_during_capture_or_before_input(self):
        for attr, value in [('exists', False), ('capture_target_signature', (18, 1920, 1080)),
                            ('capture_target_signature', (17, 1280, 720)),
                            ('is_foreground', Mock(return_value=False))]:
            with self.subTest(attr=attr), patch.object(self.window, attr, getattr(self.window, attr)):
                self.executor.feature_set.find_feature.return_value = [Mock(confidence=.99)]
                self.assertIn('切换', self.run_frames([self.scene()],
                              change=lambda: setattr(self.window, attr, value)))
        def lose_focus(*args, **kwargs):
            self.window.is_foreground.return_value = False
            return [Mock(confidence=.99)]
        self.executor.feature_set.find_feature.side_effect = lose_focus
        self.assertIn('切换', self.run_frames([self.scene()]))
        self.click.assert_not_called()

    def test_existing_game(self):
        self.assertIn('超时', self.run_frames([self.scene(), self.scene(tick=2)], False))
        frames = [self.scene('roam', tick=t) for t in (30, 60)]
        self.assertIn('超时', self.run_frames(frames.copy()))
        self.assertIsNone(self.run_frames(frames, False))
        self.click.assert_not_called()
