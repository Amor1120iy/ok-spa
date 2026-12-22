import unittest
from unittest.mock import Mock

from src.daily_rewards import RewardsError
from src.tasks.DailyAssistanceTask import (
    AssistanceRunner, DailyAssistanceTask, DISPATCH, MONTHLY, ROAM, target,
)


def rows(*words):
    return [(word, 640, 540) for word in words]


class TestDailyAssistance(unittest.TestCase):
    def setUp(self):
        self.monthly = rows("小月卡", "每日奖励", "免费领取")
        self.dispatch = rows("地产派遣", "空闲", "派遣中1/3", "一键派遣")
        self.session = Mock()
        self.session.stopped.return_value = False
        self.session.input_ready.return_value = True, "", ""
        self.reader = Mock()
        self.runner = AssistanceRunner(self.session, reader=self.reader, sections=("roam",))
        self.runner._capture = Mock()

    def test_defaults(self):
        task = DailyAssistanceTask(Mock(), None)
        self.assertEqual("Off", task.default_config["Assistance Mode"])
        self.assertIsNotNone(task.validate_config("Assistance Mode", "unknown"))

    def test_ambiguous_or_paid(self):
        for extra in ("续订", "充值", "已领取", "免费领取", "购买礼包"):
            self.assertIsNone(target(MONTHLY, self.monthly + rows(extra)))
        self.assertIsNone(target(DISPATCH, rows("地产派遣", "空闲", "派遣中3/3", "一键派遣")))
        self.assertIsNone(target(DISPATCH, self.dispatch + rows("确认")))
        self.assertIsNone(target(MONTHLY, self.dispatch))

    def test_stable_monthly(self):
        self.reader.words.return_value = self.monthly
        self.reader.scene.return_value = "got"
        self.runner.assist(MONTHLY)
        self.session.click.assert_called_once_with(640, 540)

    def test_dispatch_success(self):
        self.reader.words.side_effect = [self.dispatch, self.dispatch, rows("派遣成功")]
        self.runner.assist(DISPATCH)
        self.session.click.assert_called_once()

    def test_unstable_or_stopped(self):
        self.reader.words.side_effect = [self.monthly, self.dispatch]
        with self.assertRaises(RewardsError):
            self.runner.assist(MONTHLY)
        self.session.stopped.return_value = True
        with self.assertRaises(RewardsError):
            self.runner.assist(DISPATCH)
        self.session.click.assert_not_called()

    def test_unknown_outcome_never_repeats(self):
        self.reader.words.return_value = self.dispatch
        with self.assertRaisesRegex(
                RewardsError,
                "Action result was not confirmed; verify it manually and do not click again\."):
            self.runner.assist(DISPATCH)
        self.session.click.assert_called_once()

    def test_roam_only(self):
        import numpy as np
        self.runner._capture.return_value = np.zeros((720, 1280, 3), dtype=np.uint8)
        self.runner.run = Mock(return_value=Mock(outcome="completed", returned_home=True))
        self.runner.assist(ROAM)
        self.assertEqual(tuple(self.runner.enabled_sections), ("roam",))
        self.runner.run.assert_called_once()
