import json
import shutil
import tempfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

import numpy as np

from src.pending_charges import PendingChargeLedger
from src.task_profiles import execute, parse_plan, ProfileError
from src.tasks.AutoEstateTask import AutoEstateTask
from src.tasks.TaskProfileTask import TaskProfileTask


class _StopBeforeRun(RuntimeError):
    pass


class TestProfileStepForeground(TestCase):
    """A step must be brought forward the way a one-time run is."""

    def test_a_step_prepares_the_window_between_the_plan_and_the_child(self):
        task = TaskProfileTask.__new__(TaskProfileTask)
        task._executor = Mock()
        task._executor.method = "wgc"
        task._executor.onetime_tasks = []
        task._enabled = True
        task.config = {
            "Selected Profile": "A",
            "Plan A": "estate",
            "Profile Action": "Start",
        }
        task.info_set = Mock()
        task.info = {}
        estate = AutoEstateTask(Mock(), None)
        estate.running = False
        estate.config = {"Read Only (No Claim)": True}
        task._executor.onetime_tasks = [estate]

        prepared = []

        def stop(executor):
            prepared.append(executor)
            raise _StopBeforeRun

        with patch("src.tasks.TaskProfileTask.prepare_foreground", stop), patch(
            "src.tasks.TaskProfileTask.default_ledger"
        ), patch("src.tasks.TaskProfileTask.TaskRewardsSession"), patch(
            "src.tasks.TaskProfileTask.RewardsReader"
        ), patch("src.tasks.TaskProfileTask.execute") as execute:
            def fake_execute(path, profile, steps, settings, action, ready, run_step,
                             **_kwargs):
                run_step(steps[0])
                return "done"

            execute.side_effect = fake_execute
            with self.assertRaises(_StopBeforeRun):
                task._run_plan()
        self.assertEqual(prepared, [task._executor])


class TestTaskProfiles(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "profile-A.json"
        self.steps = parse_plan("estate,daily")
        self.log = []

    def plan(self, action="Start", ready=lambda: True, settings=None, outcome=True):
        def run(name):
            self.log.append(name)
            return outcome

        return execute(self.path, "A", self.steps, settings or {}, action, ready, run)

    def test_order(self):
        self.plan()
        self.assertEqual(self.log, list(self.steps))
        with self.assertRaises(ProfileError):
            self.plan("Resume")

    def test_invalid(self):
        for text in ("daily,daily", "coffee,estate", "", "profile", "redvine,daily", "estate,"):
            with self.assertRaises(ProfileError):
                parse_plan(text)

    def test_cancel_between_steps(self):
        with self.assertRaises(ProfileError):
            self.plan(ready=Mock(side_effect=[True, False]))
        with self.assertRaises(ProfileError):
            self.plan()
        with self.assertRaises(ProfileError):
            self.plan("Resume", settings={"daily": {"readonly": False}})
        self.plan("Resume")
        self.assertEqual(self.log, list(self.steps))

    def test_interrupted_step_not_replayed(self):
        with self.assertRaises(ProfileError):
            self.plan(outcome=False)
        for action in ("Start", "Resume"):
            with self.assertRaises(ProfileError):
                self.plan(action)
        self.plan("Confirm and Skip")
        self.assertEqual(self.log, ["estate"])
        self.plan("Resume")
        self.assertEqual(self.log, list(self.steps))

    def test_torn_file(self):
        self.path.write_text("{")
        with self.assertRaises(ProfileError):
            self.plan()
        self.assertFalse(self.log)

    def test_task_snapshot_and_ledger(self):
        executor = Mock()
        estate = AutoEstateTask(executor, None)
        estate.config = dict(estate.default_config)
        executor.onetime_tasks = [estate]
        task = TaskProfileTask(executor, None)
        task.config = dict(task.default_config)
        self.assertFalse(task.run())
        task._enabled = True
        task.config.update({"Plan A": "estate", "Profile Action": "Start"})
        ledger = PendingChargeLedger(self.path.with_name("charges.json"))
        session = Mock()
        session.stopped.return_value = False
        session.input_ready.return_value = True, '', ''
        session.capture.return_value = np.zeros((720, 1280, 3), np.uint8)
        with (patch("src.tasks.TaskProfileTask.default_ledger", return_value=ledger),
              patch("src.tasks.TaskProfileTask.TaskRewardsSession", return_value=session),
              patch("src.tasks.TaskProfileTask.RewardsReader"),
              patch.object(AutoEstateTask, "run", autospec=True, return_value=True) as run):
            record = ledger.begin("test")
            self.assertFalse(task.run())
            run.assert_not_called()
            ledger.settle(record["id"])
            self.assertTrue(task.run())
            child = run.call_args.args[0]
            self.assertIsNot(child.config, estate.config)
            self.assertFalse(estate.enabled)
            self.assertTrue(child.enabled)
            task._enabled = False
            self.assertFalse(child.enabled)

    def test_cycles_interval_and_cooldown(self):
        sleeps = []
        def run(name):
            self.log.append(name)
            return True
        result = execute(self.path, "A", self.steps, {}, "Start", lambda: True, run,
                         cycles={"repeat": 2, "interval": 5, "cooldown": 2},
                         sleep=sleeps.append)
        self.assertEqual(result, "The plan is complete.")
        self.assertEqual(self.log, list(self.steps) * 2)
        self.assertEqual(sleeps, [2, 5, 2])

    def test_weekdays_only_checked_on_start(self):
        with self.assertRaisesRegex(ProfileError, "not one of the plan weekdays"):
            execute(self.path, "A", self.steps, {}, "Start", lambda: True,
                    lambda name: True, cycles={"weekdays": "2,3"}, weekday=0)
        execute(self.path, "A", self.steps, {}, "Start", lambda: True,
                lambda name: True, cycles={"weekdays": "2,3"}, weekday=1)

    def test_changing_cycles_blocks_resume(self):
        with self.assertRaises(ProfileError):
            execute(self.path, "A", self.steps, {}, "Start", lambda: True,
                    lambda name: name != "daily")
        with self.assertRaises(ProfileError):
            execute(self.path, "A", self.steps, {}, "Resume", lambda: True,
                    lambda name: True, cycles={"repeat": 2})

    def test_profile_ledger_blocks_resume_until_skipped(self):
        from src.profile_ledger import ProfileLedger
        ledger = ProfileLedger(self.path.with_name("profile-A-resources.json"))
        steps = parse_plan("estate,daily,training")
        def run(name):
            self.log.append(name)
            return name != "daily"
        with self.assertRaises(ProfileError):
            execute(self.path, "A", steps, {}, "Start", lambda: True, run,
                    ledger=ledger, resource_for_step=lambda step: ("energy",))
        snapshot = ledger.snapshot()
        self.assertTrue(snapshot["blocked"])
        self.assertEqual(snapshot["pending"]["step"], "daily")
        self.assertEqual(snapshot["pending"]["resources"], ["energy"])
        with self.assertRaises(ProfileError):
            execute(self.path, "A", steps, {}, "Resume", lambda: True,
                    lambda name: True, ledger=ledger,
                    resource_for_step=lambda step: ("energy",))
        execute(self.path, "A", steps, {}, "Confirm and Skip", lambda: True,
                lambda name: True, ledger=ledger)
        self.assertFalse(ledger.snapshot()["blocked"])
        self.assertEqual(ledger.snapshot()["archives"][-1]["resolution"], "skipped_by_user")
        execute(self.path, "A", steps, {}, "Resume", lambda: True, run,
                ledger=ledger, resource_for_step=lambda step: ("energy",))
        self.assertEqual(self.log, ["estate", "daily", "training"])
        self.assertFalse(ledger.snapshot()["blocked"])

    def test_corrupt_profile_ledger_blocks_start(self):
        from src.profile_ledger import ProfileLedger
        ledger = ProfileLedger(self.path.with_name("profile-A-resources.json"))
        ledger.path.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(ProfileError, "ledger cannot be read or is corrupt"):
            execute(self.path, "A", self.steps, {}, "Start", lambda: True,
                    lambda name: True, ledger=ledger)
        self.assertFalse(self.log)

    def test_ledger_pending_without_checkpoint_pending_can_be_confirmed(self):
        from src.profile_ledger import ProfileLedger
        ledger = ProfileLedger(self.path.with_name("profile-A-resources.json"))
        steps = parse_plan("estate,daily")

        def run(name):
            self.log.append(name)
            return name != "daily"

        with self.assertRaises(ProfileError):
            execute(self.path, "A", steps, {}, "Start", lambda: True, run,
                    ledger=ledger, resource_for_step=lambda step: ("energy",))
        self.assertTrue(ledger.snapshot()["blocked"])
        # A checkpoint that settled without settling the ledger leaves only the
        # resource record outstanding; Resume must stay refused, and Confirm
        # and Skip archives it without replaying the step.
        state = json.loads(self.path.read_text("utf-8"))
        state.update(pending=False, next=1)
        self.path.write_text(json.dumps(state), encoding="utf-8")
        before = list(self.log)
        with self.assertRaises(ProfileError):
            execute(self.path, "A", steps, {}, "Resume", lambda: True,
                    lambda name: True, ledger=ledger)
        self.assertEqual(self.log, before)
        self.assertEqual(
            execute(self.path, "A", steps, {}, "Confirm and Skip", lambda: True,
                    lambda name: True, ledger=ledger),
            "Archived the resource record that needed a check; nothing new was run.")
        self.assertFalse(ledger.snapshot()["blocked"])
        self.assertEqual(ledger.snapshot()["archives"][-1]["resolution"], "skipped_by_user")
        self.assertEqual(self.log, before)

    def test_import_export_roundtrip_and_validation(self):
        from types import SimpleNamespace
        from src.task_profiles import export_profiles_text, import_profiles_text
        estate = SimpleNamespace(
            default_config={"Read Only (No Claim)": True, "OCR Threshold": 0.75,
                            "_enabled": True, "Path": "C:/secret"},
            config={"Read Only (No Claim)": False, "OCR Threshold": 0.8,
                    "_enabled": True, "Path": "C:/secret"})
        coffee = SimpleNamespace(default_config={"Reward Claim Limit": 0, "Mode": "Daily"},
                                 config={"Reward Claim Limit": 2, "Mode": "Peak"})
        tasks = {"AutoEstateTask": estate, "AutoCoffeeTask": coffee}
        config = {"Plan A": "estate,daily", "Plan B": "training,redvine",
                  "Selected Profile": "B", "Profile Repeat": 3,
                  "Profile Interval (s)": 10, "Profile Cooldown (s)": 2,
                  "Profile Weekdays": "1,3,5"}
        text = export_profiles_text(config, tasks)
        data = __import__("json").loads(text)
        self.assertEqual(data["format"], "ok-spa-task-profiles")
        self.assertEqual(data["cycles"], {"repeat": 3, "interval": 10, "cooldown": 2,
                                          "weekdays": [1, 3, 5]})
        self.assertEqual(data["task_settings"]["AutoEstateTask"],
                         {"OCR Threshold": 0.8, "Read Only (No Claim)": False})
        self.assertNotIn("Path", text)
        defaults = {"AutoEstateTask": estate.default_config,
                    "AutoCoffeeTask": coffee.default_config}
        updates = import_profiles_text(text, defaults)
        self.assertEqual(updates["profile"]["Profile Repeat"], 3)
        self.assertEqual(updates["profile"]["Profile Weekdays"], "1,3,5")
        self.assertEqual(updates["tasks"]["AutoCoffeeTask"]["Mode"], "Peak")
        for broken in (
            "{",
            text.replace("ok-spa-task-profiles", "other"),
            text.replace('"version": 1', '"version": 99'),
            text.replace('"estate,daily"', '"daily,daily"'),
            text.replace('"repeat": 3', '"repeat": 100'),
            text.replace('"AutoEstateTask"', '"UnknownTask"'),
            text.replace('"OCR Threshold"', '"Unknown Key"'),
            text.replace('"OCR Threshold": 0.8', '"OCR Threshold": "high"'),
        ):
            with self.subTest(fragment=broken[:40]):
                with self.assertRaises(ProfileError):
                    import_profiles_text(broken, defaults)
        with self.assertRaisesRegex(ProfileError, "OCR Threshold"):
            import_profiles_text(text, defaults,
                                 validator=lambda name, key, value: "bad" if value == 0.8 else None)

    def test_apply_import_persists_through_the_framework_config(self):
        # ok.util.config.Config only writes to disk from its own __setitem__, so a
        # dict.update() import looks applied until the app restarts.  Read the
        # values back through a fresh Config to prove the write landed.
        from ok.util.config import Config
        folder = tempfile.mkdtemp(prefix="ok-spa-import-")
        try:
            estate = AutoEstateTask(Mock(), None)
            estate.config = Config("AutoEstateTask", dict(estate.default_config), folder=folder)
            executor = Mock()
            executor.onetime_tasks = [estate]
            task = TaskProfileTask(executor, None)
            task.config = Config("TaskProfileTask", dict(task.default_config), folder=folder)
            task._enabled = True
            task.apply_import(json.dumps({
                "format": "ok-spa-task-profiles", "version": 1, "selected": "A",
                "plans": {"Plan A": "estate", "Plan B": "training,redvine"},
                "cycles": {"repeat": 3, "interval": 0, "cooldown": 1, "weekdays": []},
                "task_settings": {"AutoEstateTask": {"OCR Threshold": 0.8}},
            }))
            reloaded = Config("TaskProfileTask", task.config.default, folder=folder)
            self.assertEqual(reloaded["Profile Repeat"], 3)
            estate_reloaded = Config("AutoEstateTask", estate.config.default, folder=folder)
            self.assertEqual(estate_reloaded["OCR Threshold"], 0.8)
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def test_task_apply_import_is_atomic(self):
        executor = Mock()
        estate = AutoEstateTask(executor, None)
        estate.config = dict(estate.default_config)
        executor.onetime_tasks = [estate]
        task = TaskProfileTask(executor, None)
        task.config = dict(task.default_config)
        task._enabled = True
        data = {
            "format": "ok-spa-task-profiles", "version": 1, "selected": "A",
            "plans": {"Plan A": "estate", "Plan B": "training,redvine"},
            "cycles": {"repeat": 2, "interval": 0, "cooldown": 1, "weekdays": []},
            "task_settings": {"AutoEstateTask": {"OCR Threshold": 0.8}},
        }
        import json
        task.apply_import(json.dumps(data))
        self.assertEqual(task.config["Profile Repeat"], 2)
        self.assertEqual(estate.config["OCR Threshold"], 0.8)
        before = dict(task.config)
        data["task_settings"]["AutoEstateTask"] = {"OCR Threshold": 9}
        with self.assertRaises(ProfileError):
            task.apply_import(json.dumps(data))
        self.assertEqual(task.config, before)
        self.assertEqual(estate.config["OCR Threshold"], 0.8)
