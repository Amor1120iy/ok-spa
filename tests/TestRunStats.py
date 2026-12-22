"""Tests for the read-only run statistics store, aggregation and page rows."""

import csv
import io
import json
import os
import subprocess
import sys
import textwrap
import unittest
from unittest import mock
from pathlib import Path
from tempfile import TemporaryDirectory

from ok.task.exceptions import TaskDisabledException

from src import run_stats
from src.run_stats_page import UNKNOWN, display_rows


class RunRecordTest(unittest.TestCase):
    def test_payload_carries_known_and_unknown_amounts(self):
        record = run_stats.RunRecord(task="Auto Training", task_id="m.AutoTrainingTask",
                                     scope="Category/Dungeon", mode="Fixed Number of Runs",
                                     started_ts=1000.0)
        record.add_consumption("stamina", 30)
        record.add_consumption("item", None)
        record.add_income("reward", 2)
        record.add_settled(2, "training_reward")
        record.mark_unknown("income.points")
        payload = record.payload(run_stats.RESULT_COMPLETED, ended_ts=1060.0)

        self.assertEqual(payload["duration_s"], 60.0)
        self.assertEqual(payload["consumption"], {"item": None, "stamina": 30.0})
        self.assertEqual(payload["income"], {"reward": 2.0})
        self.assertEqual(payload["settled"], 2)
        self.assertEqual(payload["settled_kinds"], {"training_reward": 2})
        self.assertIn("consumption.item", payload["unknown"])
        self.assertIn("income.points", payload["unknown"])
        self.assertEqual(payload["result"], "completed")
        self.assertTrue(payload["run_id"])

    def test_unknown_amount_is_sticky(self):
        record = run_stats.RunRecord(task="T")
        record.add_income("reward", None)
        record.add_income("reward", 5)
        self.assertIsNone(record.income["reward"])

    def test_non_numeric_amounts_are_rejected_as_unknown(self):
        record = run_stats.RunRecord(task="T")
        record.add_consumption("stamina", "12")
        record.add_consumption("stamina", True)
        self.assertIsNone(record.consumption["stamina"])

    def test_labels_drop_paths_and_ids(self):
        record = run_stats.RunRecord(task="C:\\Users\\alice\\ok-spa\\x", scope="/home/a/b")
        self.assertNotIn("\\", record.task)
        self.assertNotIn("alice", record.task)
        self.assertNotIn("/", record.scope)


class RunStatsStoreTest(unittest.TestCase):
    def setUp(self):
        self._temp = TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.dir = Path(self._temp.name)

    def test_append_and_read_roundtrip(self):
        store = run_stats.RunStatsStore(self.dir)
        record = run_stats.RunRecord(task="Auto Hotel", started_ts=10.0)
        self.assertTrue(store.append(record.payload(run_stats.RESULT_COMPLETED, ended_ts=20.0)))
        self.assertEqual(len(store.records()), 1)
        self.assertEqual(store.records()[0]["task"], "Auto Hotel")

    def test_missing_folder_is_created_on_write(self):
        store = run_stats.RunStatsStore(self.dir / "deep" / "nested")
        self.assertEqual(store.records(), [])
        self.assertTrue(store.append({"task": "x"}))
        self.assertTrue(store.path.is_file())

    def test_corrupt_file_is_quarantined_not_raised(self):
        store = run_stats.RunStatsStore(self.dir)
        store.path.write_text("{not json", encoding="utf-8")
        self.assertEqual(store.records(), [])
        backups = list(self.dir.glob("runs.corrupt-*.json"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(encoding="utf-8"), "{not json")
        self.assertTrue(store.append({"task": "after"}))

    def test_unwritable_store_returns_false_and_does_not_raise(self):
        target = self.dir / "blocked"
        target.write_text("", encoding="utf-8")
        store = run_stats.RunStatsStore(target)  # a file where a folder belongs
        self.assertEqual(store.records(), [])
        self.assertFalse(store.append({"task": "x"}))

    def test_record_cap_keeps_newest(self):
        store = run_stats.RunStatsStore(self.dir, max_records=3)
        for index in range(6):
            store.append({"task": f"t{index}"})
        self.assertEqual([row["task"] for row in store.records()], ["t3", "t4", "t5"])


class SummariseTest(unittest.TestCase):
    def test_groups_by_task_and_scope(self):
        records = [
            {"task": "Auto Training", "scope": "A/B", "result": "completed",
             "duration_s": 100.0, "settled": 2, "consumption": {"stamina": 30},
             "income": {"reward": 1}, "unknown": []},
            {"task": "Auto Training", "scope": "A/B", "result": "failed",
             "duration_s": 50.0, "settled": 0, "consumption": {"stamina": 0},
             "income": {}, "unknown": ["income.reward"]},
            {"task": "Auto Hotel", "scope": "lowest", "result": "completed",
             "duration_s": 20.0, "settled": 0, "consumption": {},
             "income": {"rooms": 4}, "unknown": []},
        ]
        rows = run_stats.summarise(records)
        self.assertEqual(len(rows), 2)
        grouped = {row["scope"]: row for row in rows}
        training = grouped["A/B"]
        self.assertEqual(training["runs"], 2)
        self.assertEqual(training["completed"], 1)
        self.assertEqual(training["failed"], 1)
        self.assertEqual(training["duration_total_s"], 150.0)
        self.assertEqual(training["avg_duration_s"], 75.0)
        self.assertEqual(training["settled"], 2)
        self.assertEqual(training["consumption"], {"stamina": 30.0})
        self.assertEqual(training["unknown"], ["income.reward"])
        self.assertEqual(grouped["lowest"]["income"], {"rooms": 4.0})

    def test_unknown_total_stays_unknown(self):
        records = [
            {"task": "T", "scope": "s", "result": "completed", "duration_s": 10.0,
             "consumption": {"stamina": 10}},
            {"task": "T", "scope": "s", "result": "completed", "duration_s": 10.0,
             "consumption": {"stamina": None}},
        ]
        rows = run_stats.summarise(records)
        self.assertIsNone(rows[0]["consumption"]["stamina"])

    def test_missing_duration_does_not_fake_an_average(self):
        rows = run_stats.summarise([
            {"task": "T", "scope": "s", "result": "stopped", "duration_s": None},
        ])
        self.assertIsNone(rows[0]["avg_duration_s"])
        self.assertEqual(rows[0]["duration_known_runs"], 0)


class CsvTest(unittest.TestCase):
    def test_csv_marks_unknown_and_omits_private_fields(self):
        text = run_stats.csv_text([
            {"run_id": "1", "task": "Auto Training", "scope": "A/B", "mode": "m",
             "result": "completed", "started_at": "2026-01-01T00:00:00",
             "ended_at": "2026-01-01T00:01:00", "duration_s": 60.0, "settled": 1,
             "consumption": {"stamina": None}, "income": {}, "unknown": ["consumption.stamina"],
             "uid": "123456789", "account": "someone", "path": "C:/Users/alice"},
        ])
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[0], list(run_stats.CSV_COLUMNS))
        self.assertEqual(len(rows), 2)
        self.assertIn("unknown", rows[1][0 + 9])
        for private in ("123456789", "someone", "alice"):
            self.assertNotIn(private, text)

    def test_export_writes_a_file_and_tolerates_a_bad_folder(self):
        with TemporaryDirectory() as temp:
            target = run_stats.export_csv([{"task": "T"}], Path(temp) / "out.csv")
            self.assertIsNotNone(target)
            self.assertTrue(target.is_file())
            blocked = Path(temp) / "afile"
            blocked.write_text("", encoding="utf-8")
            self.assertIsNone(run_stats.export_csv([{"task": "T"}], blocked / "out.csv"))


class _DemoTask(run_stats.RunStatsMixin):
    name = "Demo Task"

    def __init__(self, store, behaviour):
        self.run_stats_store = store
        self.behaviour = behaviour
        self.seen = None

    def run_scope(self):
        return "demo/scope"

    def run_mode(self):
        return "demo-mode"

    def run(self):
        self.seen = self.run_stats
        if self.behaviour == "raise":
            raise RuntimeError("boom")
        if self.behaviour == "stop":
            raise TaskDisabledException()
        if self.behaviour == "false":
            self.record_settled(1, "activity_reward")
            return False
        self.record_settled(2, "activity_reward")
        return True


class _EstateBase(run_stats.RunStatsMixin):
    """Stand-in for ``AutoEstateTask``: records income of its own step."""

    name = "Estate Step"

    def __init__(self, store):
        self.run_stats_store = store

    def run_scope(self):
        return "estate/scope"

    def run(self):
        self.record_income("estate", 3)
        return True


class _DailyChild(_EstateBase):
    """Stand-in for ``AutoDailyTask``: calls ``super().run()`` on purpose."""

    name = "Daily Plan"

    def run(self):
        self.record_settled(1, "training_reward")
        return super().run()


class _TriggerBase:
    """Stand-in for ok's TriggerTask so isinstance() can be exercised."""


class _TriggerDemo(_TriggerBase, run_stats.RunStatsMixin):
    name = "Trigger"

    def __init__(self, store):
        self.run_stats_store = store

    def run(self):
        return True


class MixinTest(unittest.TestCase):
    def setUp(self):
        self._temp = TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.store = run_stats.RunStatsStore(Path(self._temp.name))

    def test_completed_run_records_scope_and_settlement(self):
        task = _DemoTask(self.store, "ok")
        self.assertTrue(task.run())
        record = self.store.records()[0]
        self.assertEqual(record["result"], "completed")
        self.assertEqual(record["scope"], "demo/scope")
        self.assertEqual(record["mode"], "demo-mode")
        self.assertEqual(record["settled"], 2)
        self.assertIsNone(task.run_stats)
        self.assertIsNotNone(task.seen)

    def test_returning_false_is_a_failure_result(self):
        _DemoTask(self.store, "false").run()
        self.assertEqual(self.store.records()[0]["result"], "failed")

    def test_exception_keeps_the_partial_record(self):
        with self.assertRaises(RuntimeError):
            _DemoTask(self.store, "raise").run()
        self.assertEqual(self.store.records()[0]["result"], "failed")

    def test_disabled_task_is_recorded_as_stopped(self):
        with self.assertRaises(TaskDisabledException):
            _DemoTask(self.store, "stop").run()
        self.assertEqual(self.store.records()[0]["result"], "stopped")

    def test_store_failure_never_breaks_the_run(self):
        blocker = Path(self._temp.name) / "blocked"
        blocker.write_text("", encoding="utf-8")
        task = _DemoTask(run_stats.RunStatsStore(blocker), "ok")
        self.assertTrue(task.run())  # a bad store must not raise into the task

    def test_trigger_run_is_not_recorded(self):
        with mock.patch.object(run_stats, "TriggerTask", _TriggerBase):
            self.assertTrue(_TriggerDemo(self.store).run())
        self.assertEqual(self.store.records(), [])

    def test_page_rows_show_unknown_as_dash(self):
        rows = display_rows([
            {"task": "T", "scope": "", "result": "completed", "duration_s": None,
             "settled": 0, "consumption": {"stamina": None}, "income": {},
             "unknown": ["consumption.stamina"]},
        ])
        self.assertEqual(rows[0][1], UNKNOWN)
        self.assertEqual(rows[0][6], UNKNOWN)
        self.assertIn("stamina: —", rows[0][8])
        self.assertEqual(rows[0][10], "consumption.stamina")

    def test_nested_super_run_writes_exactly_one_row(self):
        task = _DailyChild(self.store)
        self.assertTrue(task.run())
        records = self.store.records()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["task"], "Daily Plan")
        # The outer record keeps the settlement and the inner income.
        self.assertEqual(records[0]["settled"], 1)
        self.assertEqual(records[0]["income"], {"estate": 3.0})
        self.assertEqual(records[0]["result"], "completed")
        self.assertIsNone(task.run_stats)

    def test_undecodable_file_is_quarantined_before_any_write(self):
        path = Path(self._temp.name) / "runs.json"
        raw = "坏".encode("gbk")
        path.write_bytes(raw)
        store = run_stats.RunStatsStore(Path(self._temp.name))
        self.assertEqual(store.records(), [])
        corrupt = list(Path(self._temp.name).glob("runs.corrupt-*.json"))
        self.assertEqual(len(corrupt), 1)
        # The original bytes survive in the quarantine copy, never overwritten.
        self.assertEqual(corrupt[0].read_bytes(), raw)
        self.assertTrue(store.append({"task": "T"}))
        self.assertEqual([row["task"] for row in store.records()], ["T"])

    def test_bom_file_is_read_not_quarantined(self):
        path = Path(self._temp.name) / "runs.json"
        path.write_text(json.dumps({"version": 1, "runs": [{"task": "T"}]}), encoding="utf-8-sig")
        self.assertEqual(len(run_stats.RunStatsStore(Path(self._temp.name)).records()), 1)
        self.assertEqual(list(Path(self._temp.name).glob("runs.corrupt-*.json")), [])

    def test_csv_escapes_formula_cells_and_keeps_a_bom(self):
        text = run_stats.csv_text([{"task": "=cmd|' /C calc'!A0", "scope": "+1",
                                    "result": "completed"}])
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[1][1], "'=cmd|' /C calc'!A0")
        self.assertEqual(rows[1][2], "'+1")
        target = run_stats.export_csv([{"task": "T"}], Path(self._temp.name) / "x.csv")
        self.assertTrue(target.read_bytes().startswith(b"\xef\xbb\xbf"))

    def test_page_rows_show_unknown_when_nothing_was_recorded(self):
        rows = display_rows([{"task": "T", "scope": "", "result": "completed",
                              "duration_s": 1.0, "settled": 0, "consumption": {},
                              "income": {}, "unknown": []}])
        self.assertEqual(rows[0][8], UNKNOWN)
        self.assertEqual(rows[0][9], UNKNOWN)

    def test_claim_task_records_confirmed_claims_before_a_failure(self):
        from src.tasks import AutoCoffeeTask as module

        task = module.AutoCoffeeTask(mock.Mock(), None)
        task.config = {**task.default_config, "Reward Claim Limit": 2}
        task.run_stats_store = self.store
        task.info_set = mock.Mock()
        task.log_warning = mock.Mock()
        task.capture_failure = mock.Mock()
        task.log_info = mock.Mock()
        with mock.patch.object(module, "record_diagnostic"), \
                mock.patch.object(module, "ClaimBudget") as budget, \
                mock.patch.object(module, "ensure_ready",
                                  side_effect=module.NavigationError("nope")):
            budget.return_value.confirmed = 2
            budget.return_value.limit = 2
            budget.return_value.with_pending.side_effect = lambda message: message
            self.assertFalse(task.run())
        record = self.store.records()[0]
        self.assertEqual(record["result"], "failed")
        self.assertEqual(record["settled"], 2)


class TaskIntegrationTest(unittest.TestCase):
    def test_scope_descriptions_exist_on_shipped_tasks(self):
        from src.tasks.AutoCoffeeTask import AutoCoffeeTask
        from src.tasks.AutoHotelTask import AutoHotelTask
        from src.tasks.AutoTrainingTask import AutoTrainingTask

        for task in (AutoCoffeeTask, AutoHotelTask, AutoTrainingTask):
            self.assertTrue(callable(getattr(task, "run_scope", None)))
            self.assertTrue(callable(getattr(task, "run_mode", None)))
        self.assertIsInstance(AutoTrainingTask.run, object)


class RunStatsPageTest(unittest.TestCase):
    def test_page_builds_and_refreshes_offscreen(self):
        # The page is a custom tab created at app startup; constructing it used
        # to pass the action bar as the Button icon and crash the main window.
        # Run Qt in a child process: ok-script's theme singleton cannot be
        # rebuilt in-process after the QApplication is destroyed.
        script = textwrap.dedent("""\
            import tempfile
            from pathlib import Path
            from PySide6.QtWidgets import QApplication
            from src import run_stats
            from src.run_stats_page import RunStatsPage

            app = QApplication([])
            store = run_stats.RunStatsStore(Path(tempfile.mkdtemp()))
            page = RunStatsPage(store=store)
            try:
                assert page.refresh_button.parent() is page.status.parent()
                assert page.refresh_button.text(), 'refresh button has no text'
                assert page.export_button.text(), 'export button has no text'
                page.refresh()
                assert page.table.rowCount() == 0, page.table.rowCount()
                assert page.status.text(), 'status stays empty'
                record = run_stats.RunRecord(task="Auto Training", scope="A/B",
                                             started_ts=1.0)
                assert store.append(record.payload(run_stats.RESULT_COMPLETED, ended_ts=2.0))
                page.refresh()
                assert page.table.rowCount() == 1, page.table.rowCount()
                assert page.table.item(0, 0).text() == "Auto Training"
            finally:
                page.deleteLater()
                app.processEvents()
        """)
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
