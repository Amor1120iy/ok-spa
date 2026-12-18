"""Offline tests for declared evidence levels and the fail-closed action gate."""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from src.action_gateway import ActionDenied, ActionGateway
from src.action_journal import ActionJournal
from src.daily import ModuleResult, build_report
from src.estate_guard import EstateGuard
from src.task_evidence import (
    ALLOW_OFFLINE_ACTIONS_KEY, EvidenceLevel, can_take_actions, evidence_by_step,
    evidence_for_step, evidence_gate_reason, worst_evidence,
)


class TestEvidencePolicy(TestCase):
    def test_every_daily_step_is_registered_with_a_conservative_level(self):
        expected = {
            "estate": "live_partial",
            "roam": "live_partial",
            "pass": "live_partial",
            "plan": "live_partial",
            "signin": "offline_verified",
            "mail": "offline_verified",
            "training": "offline_verified",
        }
        self.assertEqual(evidence_by_step(expected), expected)
        for step_id, level in expected.items():
            self.assertEqual(evidence_for_step(step_id).level.value, level, step_id)
            self.assertTrue(evidence_for_step(step_id).zh_detail)

    def test_offline_steps_need_explicit_opt_in_and_live_work_by_default(self):
        for step_id in ("estate", "roam", "pass", "plan"):
            self.assertTrue(can_take_actions(step_id), step_id)
            self.assertIsNone(evidence_gate_reason(step_id), step_id)
        for step_id in ("signin", "mail", "training"):
            self.assertFalse(can_take_actions(step_id), step_id)
            refused = evidence_gate_reason(step_id)
            self.assertIn("No input was sent", refused)
            self.assertIn(ALLOW_OFFLINE_ACTIONS_KEY, refused)
            self.assertTrue(can_take_actions(step_id, allow_offline=True))
            self.assertIsNone(evidence_gate_reason(step_id, allow_offline=True))

    def test_blocked_and_unknown_steps_cannot_be_unlocked_by_opt_in(self):
        self.assertEqual(evidence_for_step("blocked").level, EvidenceLevel.BLOCKED)
        self.assertEqual(evidence_for_step("invented").level, EvidenceLevel.UNREGISTERED)
        for step_id in ("blocked", "invented"):
            self.assertFalse(can_take_actions(step_id, allow_offline=True), step_id)
            self.assertIsNotNone(evidence_gate_reason(step_id, allow_offline=True))

    def test_group_evidence_is_the_weakest_member(self):
        self.assertEqual(worst_evidence(["estate", "training"]), "offline_verified")
        self.assertEqual(worst_evidence(["invented", "estate"]), "unregistered")
        self.assertEqual(worst_evidence(["blocked", "invented"]), "blocked")
        self.assertEqual(worst_evidence(["estate", "plan"]), "live_partial")


class TestActionCounters(TestCase):
    def test_gateway_counts_only_successful_arm_and_confirm(self):
        with TemporaryDirectory() as tmp:
            journal = ActionJournal(Path(tmp) / "guard.json")
            gateway = ActionGateway(journal)
            self.assertEqual(gateway.stats(), {"actions": 0, "verified_actions": 0})
            gateway.arm("roam", "领取")
            self.assertEqual(gateway.stats(), {"actions": 1, "verified_actions": 0})
            other = ActionGateway(journal)
            with self.assertRaises(ActionDenied):
                other.arm("roam", "重复领取")
            self.assertEqual(other.stats(), {"actions": 0, "verified_actions": 0})
            self.assertEqual(gateway.stats(), {"actions": 1, "verified_actions": 0})
            self.assertTrue(gateway.confirm("receipt changed"))
            self.assertEqual(gateway.stats(), {"actions": 1, "verified_actions": 1})
            self.assertFalse(gateway.confirm("nothing armed"))
            self.assertEqual(gateway.stats(), {"actions": 1, "verified_actions": 1})
            gateway.arm("pass", "领取")
            self.assertEqual(gateway.stats(), {"actions": 2, "verified_actions": 1})
            self.assertTrue(gateway.confirm("receipt changed"))
            self.assertEqual(gateway.stats(), {"actions": 2, "verified_actions": 2})

    def test_estate_guard_tracks_its_own_actions_and_confirmations(self):
        with TemporaryDirectory() as tmp:
            guard = EstateGuard(Path(tmp) / "estate-guard.json")
            self.assertEqual((guard.actions, guard.verified_actions), (0, 0))
            guard.arm({"ordinary": 100})
            self.assertEqual((guard.actions, guard.verified_actions), (1, 0))
            with self.assertRaises(RuntimeError):
                guard.arm({"ordinary": 100})
            self.assertEqual((guard.actions, guard.verified_actions), (1, 0))
            guard.confirm({"ordinary": 100}, {"ordinary": 200}, "balance changed")
            self.assertEqual((guard.actions, guard.verified_actions), (1, 1))

    def test_report_sums_actions_not_inferred_from_status(self):
        now = datetime.now().astimezone()
        results = [
            ModuleResult(module="daily_rewards", status="partial", success=False,
                         outcome="one_claim_failed", actions=2, verified_actions=1),
            ModuleResult(module="city_estate", status="completed", success=True,
                         outcome="verified", actions=1, verified_actions=1),
        ]
        report = build_report(
            run_id="counts", started_at=now, finished_at=now,
            duration_seconds=0.0, results=results, message="test",
            task_name="TaskEvidenceTest",
        )
        self.assertEqual(report["actions"], 3)
        self.assertEqual(report["verified_actions"], 2)
        self.assertEqual(report["modules"][0]["verified_actions"], 1)


class TestTrainingEvidenceGate(TestCase):
    def make_task(self):
        from src.tasks.AutoTrainingTask import AutoTrainingTask

        task = AutoTrainingTask(Mock(), None)
        task.config = dict(task.default_config)
        task.info_set = Mock()
        task.log_info = Mock()
        task.log_warning = Mock()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        task._reports_dir = Mock(return_value=Path(tmp.name) / "training")
        return task

    def test_default_refuses_before_the_runner_is_called(self):
        task = self.make_task()
        task._run_training = Mock()
        with patch("src.tasks.AutoTrainingTask.record_event"), \
                patch("src.tasks.AutoTrainingTask.record_diagnostic"), \
                patch("src.tasks.AutoTrainingTask.write_report") as write:
            self.assertFalse(task.run())
        task._run_training.assert_not_called()
        saved = write.call_args.args[0]
        self.assertEqual(saved["status"], "blocked")
        self.assertEqual(saved["actions"], 0)
        self.assertEqual(saved["verified_actions"], 0)
        self.assertEqual(saved["modules"][0]["outcome"], "evidence_gate")
        self.assertEqual(saved["modules"][0]["evidence"], "offline_verified")
        self.assertEqual(saved["evidence"], {"training": "offline_verified"})
        self.assertIn("No input was sent", saved["message"])

    def test_explicit_opt_in_reaches_the_runner(self):
        task = self.make_task()
        task.config[ALLOW_OFFLINE_ACTIONS_KEY] = True
        outcome = ModuleResult(module="auto_training", status="completed", success=True,
                               outcome="verified", evidence="offline_verified")
        task._run_training = Mock(return_value=(None, outcome))
        with patch("src.tasks.AutoTrainingTask.record_event"), \
                patch("src.tasks.AutoTrainingTask.record_diagnostic"), \
                patch("src.tasks.AutoTrainingTask.write_report") as write:
            self.assertTrue(task.run())
        task._run_training.assert_called_once_with()
        self.assertEqual(write.call_args.args[0]["status"], "completed")


class TestDailyEvidenceGate(TestCase):
    def make_task(self):
        from src.tasks.AutoDailyTask import AutoDailyTask
        from src.estate_guard import EstateGuard
        from src.daily_plan import DAILY_STEPS

        task = AutoDailyTask(Mock(), None)
        task.config = dict(task.default_config)
        for step in DAILY_STEPS:
            task.config[step.config_key] = False
        task.config["Read Only (No Claim)"] = False
        task.info_set = Mock()
        task.log_info = Mock()
        task.log_warning = Mock()
        task.sleep = Mock()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.temp = Path(tmp.name)
        task._reports_dir = lambda: self.temp / "reports" / "daily"
        task._guard = EstateGuard(self.temp / "configs" / "estate-guard.json")
        return task

    def saved_report(self, task):
        import json

        files = list(task._reports_dir().glob("*.json"))
        self.assertEqual(len(files), 1)
        return json.loads(files[0].read_text(encoding="utf-8"))

    def test_offline_group_blocks_first_and_skips_later_groups_without_runner(self):
        from src.daily_plan import ORDER_KEY
        from src.tasks.AutoDailyTask import AutoDailyTask

        task = self.make_task()
        task.config.update({
            ORDER_KEY: ["training", "roam"], "Claim Roam Rewards": True,
            "Run Auto Training": True,
        })
        task._run_training = Mock()
        with patch("src.tasks.AutoDailyTask.DailyRewardsRunner") as rewards, \
                patch("src.tasks.AutoDailyTask.DailyExtrasRunner") as extras, \
                patch("src.tasks.AutoDailyTask.record_event"), \
                patch("src.tasks.AutoDailyTask.record_diagnostic"):
            self.assertFalse(task.run())
        task._run_training.assert_not_called()
        rewards.assert_not_called()
        extras.assert_not_called()
        report = self.saved_report(task)
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(len(report["modules"]), 1)
        module = report["modules"][0]
        self.assertEqual(module["outcome"], "evidence_gate")
        self.assertEqual(module["evidence_by_step"], {"training": "offline_verified"})
        self.assertEqual(report["actions"], 0)
        self.assertEqual(report["verified_actions"], 0)
        self.assertIn("Skipped remaining daily steps", report["message"])
        self.assertIn("roam", report["message"])

    def test_explicit_opt_in_allows_training_and_records_counts(self):
        from src.daily_plan import ORDER_KEY

        task = self.make_task()
        task.config.update({
            ORDER_KEY: ["training"], "Run Auto Training": True,
            ALLOW_OFFLINE_ACTIONS_KEY: True,
        })
        outcome = ModuleResult(
            module="auto_training", status="completed", success=True,
            outcome="verified", evidence="offline_verified",
            evidence_by_step={"training": "offline_verified"},
            actions=2, verified_actions=1,
        )
        task._run_training = Mock(return_value=(None, outcome))
        with patch("src.tasks.AutoDailyTask.DailyRewardsRunner") as rewards, \
                patch("src.tasks.AutoDailyTask.DailyExtrasRunner") as extras, \
                patch("src.tasks.AutoDailyTask.record_event"), \
                patch("src.tasks.AutoDailyTask.record_diagnostic"):
            self.assertTrue(task.run())
        task._run_training.assert_called_once_with()
        rewards.assert_not_called()
        extras.assert_not_called()
        report = self.saved_report(task)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["actions"], 2)
        self.assertEqual(report["verified_actions"], 1)
        self.assertEqual(report["evidence"], {"training": "offline_verified"})
        self.assertIn("Evidence: training=offline_verified.", report["message"])
