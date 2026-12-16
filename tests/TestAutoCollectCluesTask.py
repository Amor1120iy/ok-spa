import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

import cv2
from ok import Box
from ok.core.translation import get_translations
from ok.feature.FeatureSet import FeatureSet

from src.tasks.AutoCollectCluesTask import (
    CLUE_INTERFACE_TEMPLATE,
    CLUE_TEMPLATES,
    SAME_CLUE_REARM_SECONDS,
    AutoCollectCluesTask,
    deduplicate_clue_boxes,
)


class TestAutoCollectCluesTask(unittest.TestCase):
    CLUE_SOURCE_IMAGE = "clue_collection_16x10.png"
    NEGATIVE_IMAGES = (
        "login_screen.png",
        "auto_battle_pending.png",
        "auto_battle_locked.png",
        "auto_resolve_prompt.png",
        "auto_dodge_prompt.png",
        "skip_story_screen.png",
    )
    NATIVE_GEOMETRY = {
        CLUE_INTERFACE_TEMPLATE: (1742, 172, 218, 66),
        CLUE_TEMPLATES[0]: (668, 1012, 108, 94),
        CLUE_TEMPLATES[1]: (1068, 1138, 134, 98),
        CLUE_TEMPLATES[2]: (1188, 390, 116, 80),
    }
    SCALED_GEOMETRY = {
        CLUE_INTERFACE_TEMPLATE: (968, 95, 121, 37),
        CLUE_TEMPLATES[0]: (371, 562, 60, 52),
        CLUE_TEMPLATES[1]: (594, 632, 74, 54),
        CLUE_TEMPLATES[2]: (660, 217, 64, 44),
    }

    def make_task(self):
        task = AutoCollectCluesTask(Mock(), None)
        task.config = dict(task.default_config)
        task.executor.frame = Mock(shape=(1440, 2304, 3))
        task.click_box = Mock()
        task.info_set = Mock()
        task.log_info = Mock()
        task._is_foreground = lambda: True
        task.find_one = Mock(return_value=Mock(confidence=0.97))
        task.find_feature = Mock(return_value=[])
        return task

    def set_candidates(self, task, candidates_by_template):
        task.find_feature = Mock(
            side_effect=lambda name, **kwargs: list(candidates_by_template.get(name, []))
        )

    def full_frame_calls(self, task, frame, threshold=0.8):
        return [
            call(
                name,
                threshold=threshold,
                frame=frame,
                x=0,
                y=0,
                to_x=1,
                to_y=1,
                limit=0,
            )
            for name in CLUE_TEMPLATES
        ]

    def test_registered_as_default_enabled_top_level_trigger(self):
        from src.config import config

        self.assertIn(
            ["src.tasks.AutoCollectCluesTask", "AutoCollectCluesTask"],
            config["trigger_tasks"],
        )
        task = self.make_task()
        self.assertTrue(task.default_config["_enabled"])
        self.assertGreater(task.trigger_interval, 0)
        self.assertIsNone(getattr(task, "trigger_branch", None))
        self.assertIn("template_matching", config)

    def test_compiled_task_list_translation(self):
        task = self.make_task()
        tr = get_translations("zh_CN").gettext
        self.assertEqual(tr(task.name), "自动收集线索")
        self.assertEqual(
            tr(task.description),
            "识别到线索收集界面时自动点击画面中的线索，仅在游戏窗口处于前台时生效。",
        )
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

    def test_requires_interface_marker_before_matching_clues(self):
        task = self.make_task()
        frame = task.executor.frame
        task.find_one = Mock(return_value=None)
        with patch("src.tasks.AutoCollectCluesTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        task.find_one.assert_called_once_with(
            CLUE_INTERFACE_TEMPLATE,
            threshold=0.8,
            frame=frame,
            x=0,
            y=0,
            to_x=1,
            to_y=1,
        )
        task.find_feature.assert_not_called()
        task.click_box.assert_not_called()
        self.assertEqual(task._last_click_at, 0.0)
        self.assertEqual(task._recent_clicks, [])

    def test_does_not_click_when_interface_has_no_visible_clue(self):
        task = self.make_task()
        frame = task.executor.frame
        with patch("src.tasks.AutoCollectCluesTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        self.assertEqual(task.find_feature.call_args_list, self.full_frame_calls(task, frame))
        task.click_box.assert_not_called()
        self.assertEqual(task._last_click_at, 0.0)
        self.assertEqual(task._recent_clicks, [])

    def test_single_clue_is_clicked_once_then_skipped_while_it_lingers(self):
        task = self.make_task()
        frame = task.executor.frame
        clue = Box(500, 300, 134, 98, 0.99, CLUE_TEMPLATES[1])
        self.set_candidates(task, {CLUE_TEMPLATES[1]: [clue]})

        with patch("src.tasks.AutoCollectCluesTask.time.monotonic", return_value=100.0):
            self.assertTrue(task.run())
        self.assertEqual(task.find_feature.call_args_list, self.full_frame_calls(task, frame))
        task.click_box.assert_called_once_with(clue, after_sleep=0.1)
        self.assertEqual(task._last_click_at, 100.0)
        self.assertEqual(len(task._recent_clicks), 1)
        self.assertAlmostEqual(task._recent_clicks[0][0], (500 + 134 / 2) / 2304)
        self.assertAlmostEqual(task._recent_clicks[0][1], (300 + 98 / 2) / 1440)
        self.assertEqual(task.info_set.call_args.args, ("Last Match", "0.99"))
        task.log_info.assert_called_once()

        # 冷却期内不重检、不重复点击，即使线索图标仍然可见。
        with patch("src.tasks.AutoCollectCluesTask.time.monotonic", return_value=100.5):
            self.assertFalse(task.run())
        self.assertEqual(task.find_one.call_count, 1)
        self.assertEqual(task.click_box.call_count, 1)

        # 只有这一个线索且它仍停留：冷却结束也不立刻重复点它。
        with patch("src.tasks.AutoCollectCluesTask.time.monotonic", return_value=101.0):
            self.assertFalse(task.run())
        self.assertEqual(task.click_box.call_count, 1)

        # 图标一直没消失时，超过重新允许点击的时限后才会重试。
        with patch(
            "src.tasks.AutoCollectCluesTask.time.monotonic",
            return_value=100.0 + SAME_CLUE_REARM_SECONDS + 0.1,
        ):
            self.assertTrue(task.run())
        self.assertEqual(task.click_box.call_count, 2)

    def test_clicks_all_five_visible_clues_once_even_if_icons_remain(self):
        task = self.make_task()
        task.config["Click Cooldown (s)"] = 0.0
        boxes = [
            Box(180, 180, 108, 94, 0.99, CLUE_TEMPLATES[0]),
            Box(480, 240, 134, 98, 0.99, CLUE_TEMPLATES[1]),
            Box(860, 180, 116, 80, 0.99, CLUE_TEMPLATES[2]),
            Box(1240, 300, 134, 98, 0.99, CLUE_TEMPLATES[1]),
            Box(1740, 520, 108, 94, 0.99, CLUE_TEMPLATES[0]),
        ]
        self.set_candidates(
            task,
            {
                CLUE_TEMPLATES[0]: [boxes[0], boxes[4]],
                CLUE_TEMPLATES[1]: [boxes[1], boxes[3]],
                CLUE_TEMPLATES[2]: [boxes[2]],
            },
        )

        with patch("src.tasks.AutoCollectCluesTask.time.monotonic", return_value=100.0):
            for _ in range(5):
                self.assertTrue(task.run())
            self.assertEqual(task.click_box.call_count, 5)
            self.assertCountEqual(
                [(box.x, box.y, box.width, box.height) for box in boxes],
                [
                    (clicked.args[0].x, clicked.args[0].y, clicked.args[0].width, clicked.args[0].height)
                    for clicked in task.click_box.call_args_list
                ],
            )
            # 五个都点过且都还在画面里时，不重复点任何一个。
            self.assertFalse(task.run())
            self.assertEqual(task.click_box.call_count, 5)
            self.assertEqual(len(task._recent_clicks), 5)

            # 超过重新允许点击的时限后，这些仍可见的线索才重新参与点击。
            with patch(
                "src.tasks.AutoCollectCluesTask.time.monotonic",
                return_value=100.0 + SAME_CLUE_REARM_SECONDS + 0.1,
            ):
                self.assertTrue(task.run())
            self.assertEqual(task.click_box.call_count, 6)

    def test_leaving_interface_clears_click_memory(self):
        task = self.make_task()
        clue = Box(500, 300, 134, 98, 0.99, CLUE_TEMPLATES[1])
        self.set_candidates(task, {CLUE_TEMPLATES[1]: [clue]})

        with patch("src.tasks.AutoCollectCluesTask.time.monotonic", return_value=100.0):
            self.assertTrue(task.run())
        self.assertEqual(task.click_box.call_count, 1)

        task.find_one.return_value = None
        with patch("src.tasks.AutoCollectCluesTask.time.monotonic", return_value=101.0):
            self.assertFalse(task.run())
        self.assertEqual(task._recent_clicks, [])

        # 回到界面后，即使不到 5 秒，同一个位置的新线索也可以再次点击。
        task.find_one.return_value = Mock(confidence=0.97)
        with patch("src.tasks.AutoCollectCluesTask.time.monotonic", return_value=101.1):
            self.assertTrue(task.run())
        self.assertEqual(task.click_box.call_count, 2)

    def test_skips_without_foreground_or_frame(self):
        task = self.make_task()
        task._is_foreground = lambda: False
        with patch("src.tasks.AutoCollectCluesTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        task.find_one.assert_not_called()
        task.find_feature.assert_not_called()
        task.click_box.assert_not_called()

        task = self.make_task()
        task.executor.frame = None
        with patch("src.tasks.AutoCollectCluesTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        task.find_one.assert_not_called()
        task.find_feature.assert_not_called()
        task.click_box.assert_not_called()

    def test_drops_result_when_focus_changes_during_match(self):
        task = self.make_task()
        task._is_foreground = Mock(side_effect=[True, False])
        clue = Box(500, 300, 134, 98, 0.99, CLUE_TEMPLATES[1])
        self.set_candidates(task, {CLUE_TEMPLATES[1]: [clue]})
        with patch("src.tasks.AutoCollectCluesTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        task.click_box.assert_not_called()
        self.assertEqual(task._last_click_at, 0.0)
        self.assertEqual(task._recent_clicks, [])

    def test_deduplicates_multiple_templates_matching_the_same_clue(self):
        candidates = [
            Box(668, 1012, 108, 94, 1.0, CLUE_TEMPLATES[0]),
            Box(672, 1022, 116, 80, 0.89, CLUE_TEMPLATES[2]),
            Box(656, 1014, 134, 98, 0.737, CLUE_TEMPLATES[1]),
            Box(1068, 1138, 134, 98, 1.0, CLUE_TEMPLATES[1]),
            Box(1084, 1146, 116, 80, 0.799, CLUE_TEMPLATES[2]),
            Box(1080, 1136, 108, 94, 0.772, CLUE_TEMPLATES[0]),
            Box(1188, 390, 116, 80, 1.0, CLUE_TEMPLATES[2]),
            Box(1184, 380, 108, 94, 0.897, CLUE_TEMPLATES[0]),
            Box(1172, 382, 134, 98, 0.748, CLUE_TEMPLATES[1]),
        ]
        unique = deduplicate_clue_boxes(candidates, 2304, 1440)
        self.assertEqual(
            [(box.x, box.y, box.width, box.height) for box in unique],
            [
                (1188, 390, 116, 80),
                (668, 1012, 108, 94),
                (1068, 1138, 134, 98),
            ],
        )

    def make_feature_set(self):
        root = Path(__file__).resolve().parents[1]
        from src.config import config

        matching = config["template_matching"]
        feature_set = FeatureSet(
            False,
            None,
            matching["default_horizontal_variance"],
            matching["default_vertical_variance"],
            default_threshold=matching["default_threshold"],
            template_folder=str(root / matching["template_folder"]),
        )
        return root, feature_set

    def all_clue_hits(self, feature_set, frame, threshold):
        hits = []
        for name in CLUE_TEMPLATES:
            hits.extend(
                feature_set.find_feature(
                    frame,
                    name,
                    threshold=threshold,
                    x=0,
                    y=0,
                    to_x=1,
                    to_y=1,
                    limit=0,
                )
            )
        return hits

    def test_exported_templates_match_template_six_only(self):
        root, feature_set = self.make_feature_set()
        frame = cv2.imread(str(root / "tests" / "images" / self.CLUE_SOURCE_IMAGE))
        self.assertIsNotNone(frame)

        for name, geometry in self.NATIVE_GEOMETRY.items():
            boxes = feature_set.find_feature(
                frame,
                name,
                threshold=0.8,
                x=0,
                y=0,
                to_x=1,
                to_y=1,
                limit=1,
            )
            self.assertEqual(len(boxes), 1, name)
            box = boxes[0]
            self.assertGreater(box.confidence, 0.99, name)
            self.assertEqual((box.x, box.y, box.width, box.height), geometry, name)

        # 同一画面有三个独立线索。降低阈值会增加跨模板重复命中，但去重后仍是三个。
        clue_geometry = {
            self.NATIVE_GEOMETRY[name]
            for name in CLUE_TEMPLATES
        }
        for threshold in (0.8, 0.65):
            unique = deduplicate_clue_boxes(
                self.all_clue_hits(feature_set, frame, threshold), 2304, 1440
            )
            self.assertEqual(len(unique), 3, f"threshold {threshold}")
            self.assertEqual(
                {(box.x, box.y, box.width, box.height) for box in unique},
                clue_geometry,
            )

        # 同一 16:10 比例缩到最小支持分辨率后仍应命中，且线索数量仍是三个。
        scaled = cv2.resize(frame, (1280, 800), interpolation=cv2.INTER_AREA)
        for name, geometry in self.SCALED_GEOMETRY.items():
            boxes = feature_set.find_feature(
                scaled,
                name,
                threshold=0.8,
                x=0,
                y=0,
                to_x=1,
                to_y=1,
                limit=1,
            )
            self.assertEqual(len(boxes), 1, name)
            box = boxes[0]
            self.assertGreater(box.confidence, 0.9, name)
            self.assertEqual((box.x, box.y, box.width, box.height), geometry, name)
        scaled_clue_geometry = {
            self.SCALED_GEOMETRY[name]
            for name in CLUE_TEMPLATES
        }
        for threshold in (0.8, 0.65):
            unique = deduplicate_clue_boxes(
                self.all_clue_hits(feature_set, scaled, threshold), 1280, 800
            )
            self.assertEqual(len(unique), 3, f"scaled threshold {threshold}")
            self.assertEqual(
                {(box.x, box.y, box.width, box.height) for box in unique},
                scaled_clue_geometry,
            )

        # 其余标注截图都是负例：既没有「线索收集界面」，也不能命中任何线索模板。
        for filename in self.NEGATIVE_IMAGES:
            negative = cv2.imread(str(root / "tests" / "images" / filename))
            self.assertIsNotNone(negative)
            for name in self.NATIVE_GEOMETRY:
                boxes = feature_set.find_feature(
                    negative,
                    name,
                    threshold=0.8,
                    x=0,
                    y=0,
                    to_x=1,
                    to_y=1,
                    limit=1,
                )
                self.assertEqual(boxes, [], f"{filename} unexpectedly matched {name}")

    def test_real_frame_supports_one_or_five_visible_clues(self):
        root, feature_set = self.make_feature_set()
        source = cv2.imread(str(root / "tests" / "images" / self.CLUE_SOURCE_IMAGE))
        background = cv2.imread(str(root / "tests" / "images" / "skip_story_screen.png"))
        self.assertIsNotNone(source)
        self.assertIsNotNone(background)
        self.assertEqual(background.shape[:2], (1440, 2304))

        def frame_with(placements):
            frame = background.copy()
            for name, x, y in placements:
                tx, ty, width, height = self.NATIVE_GEOMETRY[name]
                frame[y:y + height, x:x + width] = source[ty:ty + height, tx:tx + width]
            return frame

        cases = [
            ([("线索1", 420, 300)], 1),
            (
                [
                    ("线索", 180, 180),
                    ("线索1", 480, 240),
                    ("线索2", 860, 180),
                    ("线索1", 1240, 300),
                    ("线索", 1740, 520),
                ],
                5,
            ),
        ]
        for placements, expected_count in cases:
            frame = frame_with(placements)
            unique = deduplicate_clue_boxes(
                self.all_clue_hits(feature_set, frame, 0.8), 2304, 1440
            )
            self.assertEqual(len(unique), expected_count)
            for name, x, y in placements:
                _, _, width, height = self.NATIVE_GEOMETRY[name]
                expected_x = x + width / 2
                expected_y = y + height / 2
                self.assertTrue(
                    any(
                        abs(box.x + box.width / 2 - expected_x) <= 12
                        and abs(box.y + box.height / 2 - expected_y) <= 12
                        for box in unique
                    ),
                    f"missing clue pasted at ({x}, {y})",
                )


if __name__ == "__main__":
    unittest.main()
