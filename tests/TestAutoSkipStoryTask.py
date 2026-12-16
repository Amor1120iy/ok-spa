import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

import cv2
from ok.core.translation import get_translations
from ok.feature.FeatureSet import FeatureSet
from src.tasks.AutoSkipStoryTask import (
    AutoSkipStoryTask,
    SKIP_BUTTON_TEMPLATE,
    SKIP_BUTTON_TEMPLATE_16X9,
    SKIP_STORY_CONFIRM_BUTTON_TEMPLATE,
)


class TestAutoSkipStoryTask(unittest.TestCase):
    def make_task(self):
        task = AutoSkipStoryTask(Mock(), None)
        task.config = dict(task.default_config)
        task.click_box = Mock()
        task.info_set = Mock()
        task.log_info = Mock()
        task._is_foreground = lambda: True
        return task

    def test_registered_as_default_enabled_top_level_trigger(self):
        from src.config import config

        self.assertIn(["src.tasks.AutoSkipStoryTask", "AutoSkipStoryTask"], config["trigger_tasks"])
        task = self.make_task()
        self.assertTrue(task.default_config["_enabled"])
        self.assertEqual(task.trigger_interval, 0.15)
        self.assertIsNone(getattr(task, "trigger_branch", None))
        self.assertIn("template_matching", config)

    def test_compiled_task_list_translation(self):
        task = self.make_task()
        tr = get_translations("zh_CN").gettext
        self.assertEqual(tr(task.name), "自动跳过剧情")
        self.assertEqual(tr(task.description), "识别到剧情跳过按钮时自动点击，仅在游戏窗口处于前台时生效。")
        for text in (*task.config_description.keys(), *task.config_description.values()):
            self.assertNotEqual(tr(text), text)

    def test_default_config_and_validation(self):
        task = self.make_task()
        self.assertEqual(task.default_config["Match Threshold"], 0.8)
        self.assertEqual(task.default_config["Click Cooldown (s)"], 1.0)
        self.assertIsNone(task.validate_config("Match Threshold", 0.85))
        self.assertIsNotNone(task.validate_config("Match Threshold", 1.1))
        self.assertIsNotNone(task.validate_config("Match Threshold", True))
        self.assertIsNone(task.validate_config("Click Cooldown (s)", 5))
        self.assertIsNotNone(task.validate_config("Click Cooldown (s)", -1))
        self.assertIsNotNone(task.validate_config("Click Cooldown (s)", 61))
        self.assertIsNone(task.validate_config("unknown", "ignored"))

    def test_clicks_matched_button_once_and_enters_cooldown(self):
        task = self.make_task()
        box = Mock(confidence=0.99)
        task.find_one = Mock(side_effect=[None, box, box, None, box, box])
        with patch("src.tasks.AutoSkipStoryTask.time.monotonic", return_value=100.0):
            self.assertTrue(task.run())
        expected_calls = [
            call(SKIP_STORY_CONFIRM_BUTTON_TEMPLATE, threshold=0.8),
            call(SKIP_BUTTON_TEMPLATE, threshold=0.8),
            call(SKIP_BUTTON_TEMPLATE_16X9, threshold=0.8),
        ]
        self.assertEqual(task.find_one.call_args_list, expected_calls)
        task.click_box.assert_called_once_with(box, after_sleep=0.1, move_back=True)
        self.assertEqual(task._last_click_at, 100.0)
        task.log_info.assert_called_once()
        self.assertEqual(task.info_set.call_args.args, ("Last Match", "0.99"))

        # 冷却期内不重复点击，即使跳过按钮仍然可见。
        with patch("src.tasks.AutoSkipStoryTask.time.monotonic", return_value=100.5):
            self.assertFalse(task.run())
        self.assertEqual(task.find_one.call_count, 3)
        self.assertEqual(task.click_box.call_count, 1)

        # 冷却结束后若按钮仍在，允许再次点击。
        with patch("src.tasks.AutoSkipStoryTask.time.monotonic", return_value=101.0):
            self.assertTrue(task.run())
        self.assertEqual(task.find_one.call_count, 6)
        self.assertEqual(task.click_box.call_count, 2)

    def test_confirmation_button_takes_priority_and_is_clicked(self):
        task = self.make_task()
        confirm = Mock(confidence=0.98)
        task.find_one = Mock(return_value=confirm)
        with patch("src.tasks.AutoSkipStoryTask.time.monotonic", return_value=100.0):
            self.assertTrue(task.run())
        task.find_one.assert_called_once_with(SKIP_STORY_CONFIRM_BUTTON_TEMPLATE, threshold=0.8)
        task.click_box.assert_called_once_with(confirm, after_sleep=0.1, move_back=True)
        self.assertEqual(task._last_click_at, 100.0)
        self.assertEqual(task.info_set.call_args.args, ("Last Match", "0.98"))
        task.log_info.assert_called_once()
        self.assertIn("confirmation", task.log_info.call_args.args[0])
        self.assertTrue(task.log_info.call_args.kwargs["notify"])

    def test_confirmation_result_is_dropped_when_focus_changes_during_match(self):
        task = self.make_task()
        task._is_foreground = Mock(side_effect=[True, False])
        task.find_one = Mock(return_value=Mock(confidence=0.98))
        with patch("src.tasks.AutoSkipStoryTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        task.find_one.assert_called_once_with(SKIP_STORY_CONFIRM_BUTTON_TEMPLATE, threshold=0.8)
        task.click_box.assert_not_called()
        self.assertEqual(task._last_click_at, 0.0)

    def test_skips_without_match_or_foreground(self):
        task = self.make_task()
        task.find_one = Mock(return_value=None)
        with patch("src.tasks.AutoSkipStoryTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        self.assertEqual(task.find_one.call_args_list, [
            call(SKIP_STORY_CONFIRM_BUTTON_TEMPLATE, threshold=0.8),
            call(SKIP_BUTTON_TEMPLATE, threshold=0.8),
            call(SKIP_BUTTON_TEMPLATE_16X9, threshold=0.8),
        ])
        task.click_box.assert_not_called()

        task = self.make_task()
        task._is_foreground = lambda: False
        task.find_one = Mock(return_value=Mock(confidence=0.99))
        with patch("src.tasks.AutoSkipStoryTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        task.find_one.assert_not_called()
        task.click_box.assert_not_called()

    def test_drops_result_when_focus_changes_during_match(self):
        task = self.make_task()
        task._is_foreground = Mock(side_effect=[True, False])
        task.find_one = Mock(side_effect=[None, Mock(confidence=0.99), Mock(confidence=0.99)])
        with patch("src.tasks.AutoSkipStoryTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        task.click_box.assert_not_called()
        self.assertEqual(task._last_click_at, 0.0)

    def test_selects_the_higher_confidence_profile_match(self):
        task = self.make_task()
        legacy = Mock(confidence=0.91)
        native_169 = Mock(confidence=0.97)
        task.find_one = Mock(side_effect=[None, legacy, native_169])
        task._is_foreground = Mock(side_effect=[True, True, True])
        with patch("src.tasks.AutoSkipStoryTask.time.monotonic", return_value=100.0):
            self.assertTrue(task.run())
        task.click_box.assert_called_once_with(native_169, after_sleep=0.1, move_back=True)
        self.assertEqual(task.info_set.call_args.args, ("Last Match", "0.97"))

        task = self.make_task()
        legacy = Mock(confidence=0.95)
        task.find_one = Mock(side_effect=[None, legacy, None])
        with patch("src.tasks.AutoSkipStoryTask.time.monotonic", return_value=100.0):
            self.assertTrue(task.run())
        task.click_box.assert_called_once_with(legacy, after_sleep=0.1, move_back=True)

    def test_exported_template_matches_skip_story_screenshot(self):
        root = Path(__file__).resolve().parents[1]
        frame = cv2.imread(str(root / "tests" / "images" / "skip_story_screen.png"))
        self.assertIsNotNone(frame)
        feature_set = FeatureSet(
            False,
            None,
            0.002,
            0.002,
            default_threshold=0.8,
            template_folder=str(root / "assets" / "templates"),
        )
        boxes = feature_set.find_feature(frame, SKIP_BUTTON_TEMPLATE, threshold=0.8, limit=1)
        self.assertEqual(len(boxes), 1)
        self.assertGreater(boxes[0].confidence, 0.99)
        self.assertEqual((boxes[0].x, boxes[0].y, boxes[0].width, boxes[0].height),
                         (2158, 56, 102, 84))

        # 同一 16:10 比例缩到最小支持分辨率后仍应命中跳过按钮。
        scaled = cv2.resize(frame, (1280, 800), interpolation=cv2.INTER_AREA)
        boxes = feature_set.find_feature(scaled, SKIP_BUTTON_TEMPLATE, threshold=0.8, limit=1)
        self.assertEqual(len(boxes), 1)
        self.assertGreater(boxes[0].confidence, 0.95)
        self.assertEqual((boxes[0].x, boxes[0].y, boxes[0].width, boxes[0].height),
                         (1199, 31, 57, 47))

    def test_native_sixteen_by_nine_skip_template_and_legacy_do_not_cross_match(self):
        root = Path(__file__).resolve().parents[1]
        frame = cv2.imread(str(root / "tests" / "images" / "skip_story_screen_16x9.png"))
        self.assertIsNotNone(frame)
        self.assertEqual(frame.shape[:2], (1080, 1920))
        feature_set = FeatureSet(
            False,
            None,
            0.002,
            0.002,
            default_threshold=0.8,
            template_folder=str(root / "assets" / "templates"),
        )
        boxes = feature_set.find_feature(frame, SKIP_BUTTON_TEMPLATE_16X9, threshold=0.8, limit=1)
        self.assertEqual(len(boxes), 1)
        self.assertGreater(boxes[0].confidence, 0.95)
        self.assertEqual((boxes[0].x, boxes[0].y, boxes[0].width, boxes[0].height),
                         (1803, 53, 87, 61))
        self.assertEqual(feature_set.find_feature(frame, SKIP_BUTTON_TEMPLATE, threshold=0.8, limit=1), [])

        scaled = cv2.resize(frame, (1280, 720), interpolation=cv2.INTER_AREA)
        boxes = feature_set.find_feature(scaled, SKIP_BUTTON_TEMPLATE_16X9, threshold=0.8, limit=1)
        self.assertEqual(len(boxes), 1)
        self.assertGreater(boxes[0].confidence, 0.94)
        self.assertEqual((boxes[0].x, boxes[0].y, boxes[0].width, boxes[0].height),
                         (1202, 35, 58, 41))
        self.assertEqual(feature_set.find_feature(scaled, SKIP_BUTTON_TEMPLATE, threshold=0.8, limit=1), [])

    def test_exported_confirmation_template_matches_dialog_across_sixteen_by_nine_resolutions(self):
        root = Path(__file__).resolve().parents[1]
        frame = cv2.imread(str(root / "tests" / "images" / "skip_story_confirm_screen_16x9.png"))
        self.assertIsNotNone(frame)
        self.assertEqual(frame.shape[:2], (1440, 2560))
        feature_set = FeatureSet(
            False,
            None,
            0.002,
            0.002,
            default_threshold=0.8,
            template_folder=str(root / "assets" / "templates"),
        )
        cases = [
            ((2560, 1440), 0.99, (1460, 1088, 427, 77)),
            ((2304, 1296), 0.94, (1314, 979, 384, 69)),
            ((1920, 1080), 0.97, (1095, 816, 320, 58)),
            ((1280, 720), 0.90, (730, 544, 214, 38)),
        ]
        for (width, height), min_confidence, geometry in cases:
            with self.subTest(size=(width, height)):
                resized = frame if (width, height) == (2560, 1440) else cv2.resize(
                    frame, (width, height), interpolation=cv2.INTER_AREA
                )
                boxes = feature_set.find_feature(
                    resized, SKIP_STORY_CONFIRM_BUTTON_TEMPLATE, threshold=0.8, limit=1
                )
                self.assertEqual(len(boxes), 1)
                self.assertGreater(boxes[0].confidence, min_confidence)
                self.assertEqual(
                    (boxes[0].x, boxes[0].y, boxes[0].width, boxes[0].height), geometry
                )

        # 二次确认模板不能把只有右上角首次跳过按钮的旧剧情画面当成确认窗口。
        for name in ("skip_story_screen.png", "skip_story_screen_16x9.png"):
            with self.subTest(old_frame=name):
                old_frame = cv2.imread(str(root / "tests" / "images" / name))
                self.assertEqual(
                    feature_set.find_feature(
                        old_frame, SKIP_STORY_CONFIRM_BUTTON_TEMPLATE, threshold=0.8, limit=1
                    ),
                    [],
                )



if __name__ == "__main__":
    unittest.main()
