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
            def fake_execute(path, profile, steps, settings, action, ready, run_step):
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
