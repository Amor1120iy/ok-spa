"""Offline tests for cultivation-goal planning and read-only inventory reads."""
import json
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import Mock, patch

from src import training_goals, training_inventory, training_reader
from src.training_queue import QueueItem

CATALOGUE = {
    "version": 1,
    "provenance": {"note_zh": "测试目录", "license": "AGPL-3.0-or-later"},
    "materials": {"精炼石": {}},
    "dungeons": {
        "实战锻炼": {"drops": {"精炼石": 2}},
        "动机分析": {"drops": {"精炼石": 5}},
        "永恒与瞬息": {"drops": {"精炼石": 1}},
    },
    "weekly_dungeons": ["永恒与瞬息"],
}


def _catalogue(drop_overrides=None, weekly=None):
    data = json.loads(json.dumps(CATALOGUE))
    if drop_overrides:
        for name, drops in drop_overrides.items():
            data["dungeons"].setdefault(name, {"drops": {}})["drops"] = drops
    if weekly is not None:
        data["weekly_dungeons"] = weekly
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".json", delete=False, encoding="utf-8")
    with handle as stream:
        json.dump(data, stream, ensure_ascii=False)
    return Path(handle.name)


class _CatalogueMixin:
    def setUp(self):
        self.addCleanup(self._cleanup)

    def catalogue(self, **kwargs):
        path = _catalogue(**kwargs)
        self._paths = getattr(self, "_paths", [])
        self._paths.append(path)
        return training_goals.load_catalogue(path)

    def _cleanup(self):
        for path in getattr(self, "_paths", []):
            path.unlink(missing_ok=True)


def _reading(counts, confident=True):
    return training_inventory.InventoryReading(
        counts=counts, confident=confident,
        reason=None if confident else "库存读数无法确认")


class TestGoalParsing(unittest.TestCase):
    def test_parse_goals_reads_material_amount_and_pins_a_dungeon(self):
        goals = training_goals.parse_goals(
            "# comment\n\n精炼石=40\n材料B = 5 @ 实战锻炼\n")
        self.assertEqual(len(goals), 2)
        self.assertEqual(goals[0].material, "精炼石")
        self.assertEqual(goals[0].target, 40)
        self.assertIsNone(goals[0].dungeon)
        self.assertEqual(goals[1].dungeon, "实战锻炼")
        self.assertEqual(goals[0].label, "精炼石 × 40")

    def test_parse_goals_accepts_structured_list_and_empty_text(self):
        self.assertEqual(training_goals.parse_goals(""), ())
        self.assertEqual(
            [goal.material for goal in training_goals.parse_goals(["精炼石=2"])],
            ["精炼石"])

    def test_parse_goals_rejects_bad_lines(self):
        for bad in (
            "精炼石", "=5", "精炼石=", "精炼石=0", "精炼石=10000", "精炼石=abc",
            "精炼石=1.5", "精炼石=5@不存在的副本", "精炼石=1\n精炼石=2",
            "精炼石=1@实战锻炼\n精炼石=2@实战锻炼",
            "\n".join(f"材料{i}=1" for i in range(training_goals.GOAL_MAX_GOALS + 1)),
            None, {"material": "精炼石"},
        ):
            with self.assertRaises(training_goals.GoalError, msg=repr(bad)):
                training_goals.parse_goals(bad)

    def test_goal_mode_requires_an_explicit_boolean(self):
        self.assertFalse(training_goals.enabled({}))
        self.assertFalse(training_goals.enabled({training_goals.TRAINING_GOAL_MODE: 1}))
        self.assertTrue(
            training_goals.enabled({training_goals.TRAINING_GOAL_MODE: True}))

    def test_weekly_remaining_reads_empty_as_unknown_and_rejects_bad_values(self):
        key = training_goals.TRAINING_WEEKLY_REMAINING
        self.assertIsNone(training_goals.weekly_remaining_from_config({}))
        self.assertIsNone(training_goals.weekly_remaining_from_config({key: ""}))
        self.assertIsNone(training_goals.weekly_remaining_from_config({key: None}))
        self.assertEqual(training_goals.weekly_remaining_from_config({key: "3"}), 3)
        self.assertEqual(training_goals.weekly_remaining_from_config({key: 0}), 0)
        for bad in ("4", "-1", "x", 4, True):
            with self.assertRaises(training_goals.GoalError, msg=repr(bad)):
                training_goals.weekly_remaining_from_config({key: bad})

    def test_goal_is_frozen(self):
        goal = training_goals.Goal(material="精炼石", target=1)
        with self.assertRaises(FrozenInstanceError):
            goal.target = 2


class TestCatalogue(_CatalogueMixin, unittest.TestCase):
    def test_load_reads_drop_tables_and_derives_cost_and_category(self):
        catalogue = self.catalogue()
        self.assertEqual(catalogue.version, 1)
        drop = catalogue.by_name("实战锻炼")
        self.assertIsNotNone(drop)
        self.assertEqual(drop.category, training_reader.training_group("实战锻炼"))
        self.assertEqual(drop.cost, training_reader.training_unit("实战锻炼"))
        self.assertFalse(drop.weekly)
        self.assertTrue(catalogue.by_name("永恒与瞬息").weekly)
        self.assertEqual(catalogue.materials, ("精炼石",))
        self.assertIn("测试目录", catalogue.notes)

    def test_bundled_catalogue_loads_with_no_drop_data(self):
        catalogue = training_goals.load_catalogue()
        self.assertEqual(catalogue.version, training_goals.CATALOGUE_VERSION)
        self.assertEqual(catalogue.dungeons, ())
        self.assertEqual(
            catalogue.weekly_dungeons,
            tuple(training_reader.TRAINING_GROUPS[training_goals.WEEKLY_CATEGORY]))

    def test_for_material_orders_candidates_by_cost_per_unit(self):
        catalogue = self.catalogue()
        names = [drop.name for drop in catalogue.for_material("精炼石")]
        self.assertEqual(names[:2], ["动机分析", "实战锻炼"])
        self.assertIn("永恒与瞬息", names)
        self.assertEqual(catalogue.for_material("不存在的材料"), ())

    def test_load_rejects_malformed_catalogues(self):
        for payload in (
            [], {"version": 2}, {"version": 1, "dungeons": []},
            {"version": 1, "dungeons": {"不存在的副本": {"drops": {}}}},
            {"version": 1, "dungeons": {"实战锻炼": {"drops": {"精炼石": 0}}}},
            {"version": 1, "dungeons": {"实战锻炼": {"drops": {"精炼石": True}}}},
            {"version": 1, "dungeons": {"实战锻炼": {"drops": {" ": 1}}}},
            {"version": 1, "weekly_dungeons": "永恒与瞬息"},
            {"version": 1, "weekly_dungeons": ["不存在的副本"]},
        ):
            handle = tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False, encoding="utf-8")
            with handle as stream:
                json.dump(payload, stream, ensure_ascii=False)
            self.addCleanup(Path(handle.name).unlink, True)
            with self.assertRaises(training_goals.CatalogueError, msg=repr(payload)):
                training_goals.load_catalogue(handle.name)

    def test_missing_or_broken_file_fails_closed(self):
        with self.assertRaises(training_goals.CatalogueError):
            training_goals.load_catalogue("/definitely/missing/catalogue.json")
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False, encoding="utf-8")
        with handle as stream:
            stream.write("{not json")
        self.addCleanup(Path(handle.name).unlink, True)
        with self.assertRaises(training_goals.CatalogueError):
            training_goals.load_catalogue(handle.name)


class TestInventoryReading(unittest.TestCase):
    def test_parse_snapshot_reads_counts_and_ignores_blanks_and_comments(self):
        reading = training_inventory.parse_snapshot("精炼石=12\n\n# note\n材料B = 0\n")
        self.assertTrue(reading.confident)
        self.assertEqual(reading.count("精炼石"), 12)
        self.assertEqual(reading.count("材料B"), 0)
        self.assertEqual(reading.count("未出现"), 0)
        self.assertEqual(reading.total, 12)

    def test_parse_snapshot_keeps_read_values_and_reports_a_conflict(self):
        reading = training_inventory.parse_snapshot("精炼石=12\n精炼石=13\n材料B=2")
        self.assertFalse(reading.confident)
        self.assertEqual(reading.count("精炼石"), 12)
        self.assertEqual(reading.count("材料B"), 2)
        self.assertIn("两个不同数量", reading.reason)

    def test_parse_snapshot_marks_missing_or_unreadable_input_as_unread(self):
        for text in (None, "", "   ", "# only comments", "精炼石", "精炼石=abc",
                     "=5", "精炼石=-1", "精炼石=999999"):
            reading = training_inventory.parse_snapshot(text)
            self.assertFalse(reading.confident, msg=repr(text))
            self.assertTrue(reading.reason)
        with self.assertRaises(training_inventory.InventoryError):
            training_inventory.parse_snapshot(["精炼石=1"])

    def test_parse_snapshot_limits_rows(self):
        rows = "\n".join(f"材料{i}=1" for i in range(training_inventory.MAX_ROWS + 1))
        with self.assertRaises(training_inventory.InventoryError):
            training_inventory.parse_snapshot(rows)

    def test_parse_rows_stops_at_the_first_unreadable_row_and_keeps_earlier_ones(self):
        reading = training_inventory.parse_rows([("精炼石", "12"), ("材料B", "--")])
        self.assertFalse(reading.confident)
        self.assertEqual(reading.count("精炼石"), 12)
        self.assertEqual(reading.count("材料B"), 0)
        self.assertIn("材料B", reading.notes[0])

    def test_parse_rows_accepts_ints_and_rejects_duplicates_and_empty_input(self):
        reading = training_inventory.parse_rows([("精炼石", 12), ("材料B", 2)])
        self.assertTrue(reading.confident)
        self.assertEqual(reading.total, 14)
        self.assertFalse(training_inventory.parse_rows([]).confident)
        self.assertFalse(training_inventory.parse_rows(None).confident)
        self.assertFalse(
            training_inventory.parse_rows([("精炼石", 1), ("精炼石", 2)]).confident)

    def test_load_snapshot_treats_a_missing_key_as_unread(self):
        reading = training_inventory.load_snapshot({})
        self.assertFalse(reading.confident)
        reading = training_inventory.load_snapshot(
            {training_goals.TRAINING_INVENTORY: "精炼石=3"})
        self.assertTrue(reading.confident)
        self.assertEqual(reading.count("精炼石"), 3)


class TestGoalPlanning(_CatalogueMixin, unittest.TestCase):
    def test_plan_picks_the_cheapest_dungeon_and_respects_the_stamina_budget(self):
        catalogue = self.catalogue()
        goals = training_goals.parse_goals("精炼石=20")
        plan = training_goals.plan(
            goals, _reading({"精炼石": 0}), catalogue, available=120, reserve=0)
        self.assertIsNone(plan.blocked)
        # 动机分析 gives 5 per run, so 4 runs at 30 stamina closes the gap exactly.
        self.assertEqual([(item.dungeon, item.rounds) for item in plan.entries],
                         [("动机分析", 4)])
        self.assertEqual(plan.planned_runs, 4)
        self.assertEqual(plan.stamina, 120)

    def test_plan_stops_when_the_budget_cannot_afford_the_next_run(self):
        catalogue = self.catalogue()
        goals = training_goals.parse_goals("精炼石=20")
        plan = training_goals.plan(
            goals, _reading({"精炼石": 0}), catalogue, available=90, reserve=0)
        bounded = training_goals.plan(
            goals, _reading({"精炼石": 0}), catalogue, available=60, reserve=0)
        self.assertEqual(bounded.planned_runs, 2)
        self.assertTrue(any("仍缺" in zh for zh, _ in bounded.notes))
        self.assertGreater(plan.planned_runs, bounded.planned_runs)

    def test_plan_blocks_on_an_unconfident_inventory_or_an_exhausted_reserve(self):
        catalogue = self.catalogue()
        goals = training_goals.parse_goals("精炼石=20")
        blocked = training_goals.plan(
            goals, _reading({"精炼石": 0}, confident=False), catalogue, available=90)
        self.assertFalse(blocked.runnable)
        self.assertIn("库存", blocked.blocked)
        reserve_blocked = training_goals.plan(
            goals, _reading({"精炼石": 0}), catalogue, available=30, reserve=30)
        self.assertFalse(reserve_blocked.runnable)
        self.assertIn("体力预算不足", reserve_blocked.blocked)

    def test_plan_without_a_stamina_reading_plans_by_gap_only(self):
        catalogue = self.catalogue()
        goals = training_goals.parse_goals("精炼石=20")
        plan = training_goals.plan(goals, _reading({"精炼石": 0}), catalogue, available=None)
        self.assertTrue(plan.runnable)
        self.assertTrue(any("未提供体力读数" in zh for zh, _ in plan.notes))

    def test_plan_never_touches_a_weekly_dungeon_while_the_count_is_unknown(self):
        catalogue = self.catalogue(drop_overrides={"永恒与瞬息": {"精炼石": 1}},
                                   weekly=["永恒与瞬息"])
        goals = training_goals.parse_goals("精炼石=5@永恒与瞬息")
        plan = training_goals.plan(
            goals, _reading({"精炼石": 0}), catalogue, available=600)
        self.assertEqual(plan.entries, ())
        self.assertTrue(any("周本" in zh for zh, _ in plan.notes))

    def test_plan_shares_the_weekly_clear_budget_between_weekly_dungeons(self):
        catalogue = self.catalogue(
            drop_overrides={"永恒与瞬息": {"精炼石": 1}, "告别与焚毁": {"精炼石": 1}},
            weekly=["永恒与瞬息", "告别与焚毁"])
        goals = training_goals.parse_goals("精炼石=9@永恒与瞬息")
        plan = training_goals.plan(
            goals, _reading({"精炼石": 0}), catalogue, available=600,
            weekly_remaining=2)
        self.assertEqual(plan.weekly_used, 2)
        self.assertLessEqual(plan.weekly_used, 2)

    def test_plan_reports_materials_without_drop_data_and_skips_them(self):
        catalogue = self.catalogue()
        goals = training_goals.parse_goals("未知材料=5")
        plan = training_goals.plan(goals, _reading({"未知材料": 0}), catalogue, available=90)
        self.assertEqual(plan.entries, ())
        self.assertTrue(any("没有" in zh and "掉落数据" in zh for zh, _ in plan.notes))

    def test_plan_rejects_an_empty_goal_list_and_bad_stamina(self):
        catalogue = self.catalogue()
        with self.assertRaises(training_goals.GoalError):
            training_goals.plan((), _reading({}), catalogue, available=90)
        with self.assertRaises(training_goals.GoalError):
            training_goals.plan(training_goals.parse_goals("精炼石=1"), _reading({}),
                                catalogue, available=True)

    def test_plan_coalesces_adjacent_runs_and_caps_queue_entries(self):
        catalogue = self.catalogue()
        goals = training_goals.parse_goals("精炼石=20")
        plan = training_goals.plan(
            goals, _reading({"精炼石": 0}), catalogue, available=600)
        self.assertEqual(len(plan.entries), 1)
        self.assertIsInstance(plan.entries[0], QueueItem)
        self.assertEqual(plan.entries[0].category,
                         training_reader.training_group("动机分析"))

    def test_notes_are_bilingual_pairs(self):
        catalogue = self.catalogue()
        goals = training_goals.parse_goals("精炼石=20")
        plan = training_goals.plan(goals, _reading({"精炼石": 0}), catalogue,
                                   available=None)
        self.assertTrue(plan.notes)
        for zh, en in plan.notes:
            self.assertIsInstance(zh, str)
            self.assertIsInstance(en, str)
        self.assertTrue(training_goals.notes_zh(plan))
        self.assertTrue(training_goals.notes_en(plan))

    def test_plan_text_summarises_entries_and_gaps(self):
        catalogue = self.catalogue()
        goals = training_goals.parse_goals("精炼石=20")
        plan = training_goals.plan(goals, _reading({"精炼石": 5}), catalogue, available=90)
        text = training_goals.plan_text(plan)
        self.assertIn("Plan:", text)
        self.assertIn("精炼石: 5/20", text)
        blocked = training_goals.plan(
            goals, _reading({}, confident=False), catalogue, available=90)
        self.assertEqual(training_goals.plan_text(blocked), blocked.blocked)


class TestGoalSafety(_CatalogueMixin, unittest.TestCase):
    def test_missing_is_not_zero_and_different_pins_cannot_duplicate_materials(self):
        plan = training_goals.plan(training_goals.parse_goals("精炼石=4"), _reading({"B": 0}),
                                   self.catalogue(), available=90)
        self.assertFalse(plan.runnable)
        self.assertIn("库存", plan.blocked)
        for bad in ("精炼石=2@实战锻炼\n精炼石=2@动机分析", "精炼石=2@"):
            with self.assertRaises(training_goals.GoalError):
                training_goals.parse_goals(bad)

    def test_split_queue_co_drops_and_limited_budget(self):
        catalogue = self.catalogue(drop_overrides={"动机分析": {"A": 1, "B": 2}})
        goals = training_goals.parse_goals("A=12\nB=24")
        reading = _reading({"A": 0, "B": 0})
        plan = training_goals.plan(goals, reading, catalogue, available=400, reserve=40)
        self.assertEqual([i.rounds for i in plan.entries], [8, 4])
        self.assertEqual(plan.stamina, 360)
        limited = training_goals.plan(goals, reading, catalogue, available=400, max_entries=1)
        self.assertEqual(limited.planned_runs, 8)
        self.assertIn("A 预计仍缺 4", " ".join(training_goals.notes_zh(limited)))
        doubled = training_goals.plan(goals, reading, catalogue, available=360, multiplier="2x")
        self.assertEqual((doubled.planned_runs, doubled.stamina), (6, 360))

    def test_weekly_dungeons_share_cap_even_when_metadata_omits_them(self):
        catalogue = self.catalogue(drop_overrides={
            "永恒与瞬息": {"A": 1}, "告别与焚毁": {"B": 1}}, weekly=[])
        goals = training_goals.parse_goals("A=2\nB=2")
        reading = _reading({"A": 0, "B": 0})
        for limit, expected in ((None, 0), (0, 0), (3, 3)):
            plan = training_goals.plan(goals, reading, catalogue, available=500,
                                       weekly_remaining=limit)
            self.assertEqual(plan.planned_runs, expected)
            self.assertFalse(plan.runnable)

    def test_queue_honours_reserve_and_never_replays_a_snapshot(self):
        from src.tasks.AutoTrainingTask import AutoTrainingTask
        from src.training import TrainingReport
        task = AutoTrainingTask(Mock(), None)
        task.config = dict(task.default_config)
        task.config.update({"Training Goal Mode": True, "Training Goals": "精炼石=5",
                            "Training Inventory Snapshot": "精炼石=0", "Training Reserved Stamina": 40})
        task.log_info = Mock()
        with patch.object(training_goals, "load_catalogue", return_value=self.catalogue()), \
                patch("src.training_queue.TrainingQueueRunner") as factory:
            factory.return_value.run.return_value = TrainingReport(outcome="blocked")
            task._run_training()
            self.assertEqual(factory.call_args.kwargs["reserve"], 40)
            self.assertEqual(factory.call_args.kwargs["multiplier"], "1x")
            self.assertIn("精炼石=0", task.config["Training Inventory Snapshot"])
            task._run_training()
            factory.assert_called_once()

    def test_open_bag_read_is_never_an_input_or_a_queue_run(self):
        import numpy as np
        from src.tasks.AutoTrainingTask import AutoTrainingTask
        task = AutoTrainingTask(Mock(), None)
        task.config = dict(task.default_config)
        task.config.update({"Training Goal Mode": True, "Training Goals": "A=20"})
        task._enabled = True
        task.next_frame = Mock(return_value=np.zeros((720, 1280, 3), dtype=np.uint8))
        task.sleep = Mock()
        task.exit_is_set = Mock(return_value=False)
        task._is_foreground = Mock(return_value=True)
        task.click_relative = Mock()
        task.send_key = Mock()
        words = [("背包", 100, 20), ("养成材料", 200, 80), ("A×4", 350, 200)]
        with patch("src.daily_rewards_reader.RewardsReader.words") as ocr, \
                patch("src.training_queue.TrainingQueueRunner") as queue, \
                patch("src.daily_rewards.wait_while_paused", return_value=True):
            for second, ok in [(words, True), (words[:2], False), (words[1:], False),
                               (words + words[2:], False), (words[:2] + [("A×7", 1, 1)], False)]:
                ocr.side_effect = [words, second]
                report, result = task._run_training()
                self.assertEqual(result.success, ok)
                self.assertIn("A=4", result.report)
                self.assertEqual(report.mode, "scan")
            task._is_foreground.return_value = False
            _, result = task._run_training()
            self.assertFalse(result.success)
            queue.assert_not_called()
            task.click_relative.assert_not_called()
            task.send_key.assert_not_called()
            self.assertEqual(task.config["Training Inventory Snapshot"], "")


class TestGoalValidation(unittest.TestCase):
    def test_validation_error_covers_every_key(self):
        self.assertIsNone(training_goals.validation_error(
            training_goals.TRAINING_GOAL_MODE, True))
        self.assertIn("true or false", training_goals.validation_error(
            training_goals.TRAINING_GOAL_MODE, "yes"))
        self.assertIsNone(training_goals.validation_error(
            training_goals.TRAINING_GOALS, "精炼石=1"))
        self.assertIsNone(training_goals.validation_error(
            training_goals.TRAINING_GOALS, "精炼石"))
        with self.assertRaises(training_goals.GoalError):
            training_goals.configured_plan({training_goals.TRAINING_GOALS: "精炼石"})
        self.assertIsNone(training_goals.validation_error(
            training_goals.TRAINING_INVENTORY, "精炼石=1"))
        self.assertIn("multi-line", training_goals.validation_error(
            training_goals.TRAINING_INVENTORY, ["精炼石=1"]))
        self.assertIsNone(training_goals.validation_error(
            training_goals.TRAINING_WEEKLY_REMAINING, ""))
        self.assertIn("0–3", training_goals.validation_error(
            training_goals.TRAINING_WEEKLY_REMAINING, "9"))
        self.assertIsNone(training_goals.validation_error("other", 1))


class TestGoalConfigEditors(unittest.TestCase):
    def test_goal_text_settings_use_the_framework_multiline_editor(self):
        from ok.core.config_schema import build_config_fields

        class Task:
            default_config = {}
            config_type = {}
            config_description = {}

        task = Task()
        training_goals.configure(task)
        fields = {field["key"]: field for field in build_config_fields(
            task.default_config, task.config_description, task.config_type,
            task.default_config)}
        self.assertEqual(fields[training_goals.TRAINING_GOALS]["kind"], "multiline")
        self.assertEqual(fields[training_goals.TRAINING_INVENTORY]["kind"], "multiline")
        self.assertEqual(fields[training_goals.TRAINING_GOAL_MODE]["kind"], "boolean")
        self.assertEqual(fields[training_goals.TRAINING_WEEKLY_REMAINING]["kind"], "text")


if __name__ == "__main__":
    unittest.main()
