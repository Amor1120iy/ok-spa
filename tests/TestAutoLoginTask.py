import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import cv2
from ok.core.translation import get_translations
from ok.feature.FeatureSet import FeatureSet
from src.tasks.AutoLoginTask import AutoLoginTask, LOGIN_CLICK_POINT, LOGIN_TEMPLATE


class TestAutoLoginTask(unittest.TestCase):
    def make_task(self):
        task = AutoLoginTask(Mock(), None)
        task.config = dict(task.default_config)
        task.click_relative = Mock()
        task.info_set = Mock()
        task.log_info = Mock()
        task._is_foreground = lambda: True
        return task

    def test_registered_as_default_enabled_trigger(self):
        from src.config import config

        self.assertIn(["src.tasks.AutoLoginTask", "AutoLoginTask"], config["trigger_tasks"])
        task = self.make_task()
        self.assertTrue(task.default_config["_enabled"])
        self.assertGreater(task.trigger_interval, 0)
        self.assertIn("template_matching", config)

    def test_compiled_task_list_translation(self):
        task = self.make_task()
        tr = get_translations("zh_CN").gettext
        self.assertEqual(tr(task.name), "自动登录")
        self.assertEqual(tr(task.description), "游戏启动后，识别到登录界面时自动点击屏幕进入游戏。")
        for text in (*task.config_description.keys(), *task.config_description.values()):
            self.assertNotEqual(tr(text), text)

    def test_default_config_and_validation(self):
        task = self.make_task()
        self.assertIsNone(task.validate_config("Match Threshold", 0.85))
        self.assertIsNotNone(task.validate_config("Match Threshold", 1.1))
        self.assertIsNotNone(task.validate_config("Match Threshold", True))
        self.assertIsNone(task.validate_config("Click Cooldown (s)", 5))
        self.assertIsNotNone(task.validate_config("Click Cooldown (s)", -1))
        self.assertIsNotNone(task.validate_config("Click Cooldown (s)", 61))
        self.assertIsNone(task.validate_config("unknown", "ignored"))

    def test_clicks_screen_once_when_login_screen_matches(self):
        task = self.make_task()
        box = Mock(confidence=0.99)
        task.find_one = Mock(return_value=box)
        with patch("src.tasks.AutoLoginTask.time.monotonic", return_value=100.0):
            self.assertTrue(task.run())
        task.find_one.assert_called_once_with(LOGIN_TEMPLATE, threshold=0.8)
        task.click_relative.assert_called_once_with(*LOGIN_CLICK_POINT, after_sleep=0.1)
        self.assertEqual(task._last_click_at, 100.0)
        task.log_info.assert_called_once()
        self.assertEqual(task.info_set.call_args.args, ("Last Match", "0.99"))

        # 冷却期内不重复点击，即使登录画面仍然停留。
        with patch("src.tasks.AutoLoginTask.time.monotonic", return_value=105.0):
            self.assertFalse(task.run())
        self.assertEqual(task.find_one.call_count, 1)
        self.assertEqual(task.click_relative.call_count, 1)

    def test_skips_without_match_or_foreground(self):
        task = self.make_task()
        task.find_one = Mock(return_value=None)
        with patch("src.tasks.AutoLoginTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        task.find_one.assert_called_once_with(LOGIN_TEMPLATE, threshold=0.8)
        task.click_relative.assert_not_called()

        task = self.make_task()
        task._is_foreground = lambda: False
        task.find_one = Mock(return_value=Mock(confidence=0.99))
        with patch("src.tasks.AutoLoginTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        task.find_one.assert_not_called()
        task.click_relative.assert_not_called()

    def test_drops_result_when_focus_changes_during_match(self):
        task = self.make_task()
        task._is_foreground = Mock(side_effect=[True, False])
        task.find_one = Mock(return_value=Mock(confidence=0.99))
        with patch("src.tasks.AutoLoginTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        task.click_relative.assert_not_called()
        self.assertEqual(task._last_click_at, 0.0)

    def test_exported_template_matches_login_screenshot(self):
        root = Path(__file__).resolve().parents[1]
        feature_set = FeatureSet(
            False,
            None,
            0.002,
            0.002,
            default_threshold=0.8,
            template_folder=str(root / "assets" / "templates"),
        )
        frame = cv2.imread(str(root / "tests" / "images" / "login_screen.png"))
        self.assertIsNotNone(frame)
        boxes = feature_set.find_feature(frame, LOGIN_TEMPLATE, threshold=0.8, limit=1)
        self.assertEqual(len(boxes), 1)
        self.assertGreater(boxes[0].confidence, 0.99)
        self.assertEqual((boxes[0].x, boxes[0].y, boxes[0].width, boxes[0].height),
                         (735, 428, 422, 137))


if __name__ == "__main__":
    unittest.main()
