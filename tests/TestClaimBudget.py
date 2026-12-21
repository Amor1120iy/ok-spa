from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from src.claim_budget import ClaimBudget, valid_limit
from src.pending_charges import PendingChargeLedger
from src.cardgame.runner import CardGameRunner, CardGameExit
from tests.TestCardGameRunner import FakeSession, L, click_transition, page


class TestClaimBudget(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "pending.json"
        self.ledger = PendingChargeLedger(self.path)
        self.budget = ClaimBudget("Coffee", 1, RuntimeError, self.ledger)

    def test_records_before_input_then_blocks_restart(self):
        def click():
            self.assertTrue(PendingChargeLedger(self.path).snapshot().blocked)
            raise OSError("response lost")

        with self.assertRaises(OSError):
            self.budget.dispatch(click)
        other = ClaimBudget("Redvine", 2, RuntimeError, PendingChargeLedger(self.path))
        with self.assertRaisesRegex(RuntimeError, "待核"):
            other.dispatch(lambda: self.fail("second spend"))

    def test_with_pending_annotates_message_once(self):
        self.assertEqual("已停止", self.budget.with_pending("已停止"))
        self.budget.dispatch(Mock())
        message = self.budget.with_pending("已停止")
        self.assertEqual(f"已停止。请核对待核记录 {self.budget.pending}", message)
        self.assertEqual(message, self.budget.with_pending(message))
        self.assertEqual(
            f"Stopped. 请核对待核记录 {self.budget.pending}",
            self.budget.with_pending("Stopped."),
        )

    def test_limit_and_confirmation(self):
        click = Mock()
        self.budget.dispatch(click)
        self.assertEqual("dispatched", self.ledger.pending_records()[0]["phase"])
        self.budget.received()
        self.assertFalse(self.ledger.snapshot().blocked)
        with self.assertRaises(RuntimeError):
            self.budget.dispatch(click)
        click.assert_called_once()

    def test_invalid_or_zero(self):
        for limit in [True, -1, 100, "1", 0]:
            if limit != 0:
                self.assertFalse(valid_limit(limit))
            with self.assertRaises(RuntimeError):
                ClaimBudget("Coffee", limit, RuntimeError, self.ledger).dispatch(lambda: self.fail())

    def test_coffee_stops_after_last_receipt_before_retry(self):
        from src.coffee.engine import CoffeeEngine, _RunState

        session = Mock()
        engine = CoffeeEngine(session)
        engine.claim_budget = self.budget
        engine._save = Mock()
        engine._screen = Mock()
        state = _RunState(peak=False, fast=False, stage="play", target=2)
        engine._match = lambda _, key: float(key in ("claim", "cost"))
        engine._handle_daily_claim(state, lambda: 0)
        self.assertTrue(self.ledger.snapshot().blocked)
        engine._match = lambda _, key: float(key in ("exit", "again"))
        self.assertTrue(engine._handle_daily_claim(state, lambda: 1))
        session.click.assert_called_once_with(1205, 990)
        self.assertFalse(self.ledger.snapshot().blocked)

    def test_coffee_refill_and_claim_timeout_report_record_without_settling(self):
        from src.coffee.engine import CoffeeEngine, CoffeeExit, _RunState

        for label in ("refill", "claim3"):
            with self.subTest(label=label):
                session = Mock()
                engine = CoffeeEngine(session)
                ledger = PendingChargeLedger(self.path.parent / (label + ".json"))
                budget = engine.claim_budget = ClaimBudget("Coffee", 2, CoffeeExit, ledger)
                budget.dispatch(Mock(), kind="coffee")
                engine._save = Mock()
                engine._screen = Mock()
                engine._match = lambda _, key: float(key == label)
                state = _RunState(peak=False, fast=True, stage="claim", claim_at=0)
                with self.assertRaises(CoffeeExit) as caught:
                    handler = engine._handle_refill if label == "refill" else engine._handle_reward
                    handler(state, lambda: 6)
                self.assertIn(f"待核记录 {budget.pending}", str(caught.exception))
                self.assertIn("已点取消" if label == "refill" else "没有反应", str(caught.exception))
                self.assertTrue(ledger.snapshot().blocked)
                self.assertEqual(ledger.pending_records()[0]["id"], budget.pending)
                if label == "refill":
                    session.click.assert_called_once_with(788, 763)
                else:
                    session.click.assert_not_called()

    def test_crash_between_input_and_mark_blocks_restart(self):
        click = Mock()
        with patch.object(self.ledger, "mark_dispatched", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(RuntimeError, "待核"):
                self.budget.dispatch(click, kind="coffee")
        click.assert_called_once()
        pending = PendingChargeLedger(self.path).pending_records()[0]
        self.assertEqual(pending["phase"], "prepared")
        self.assertEqual(pending["detail"], {"limit": 1, "attempt": 1})
        with self.assertRaisesRegex(RuntimeError, "待核"):
            ClaimBudget("Coffee", 1, RuntimeError, PendingChargeLedger(self.path)).preflight()

    def test_receipt_save_failure_does_not_replenish_or_continue(self):
        self.budget.dispatch(Mock())
        with patch.object(self.ledger, "settle", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(RuntimeError, "待核"):
                self.budget.received()
        self.assertEqual((self.budget.confirmed, self.budget.remaining), (0, 0))
        self.assertTrue(PendingChargeLedger(self.path).snapshot().blocked)

    def test_manual_archive_unblocks_new_run_only(self):
        self.budget.dispatch(Mock(), kind="red_vine", travel_passes=5, balance=15)
        reopened = PendingChargeLedger(self.path)
        reopened.archive_manually(self.budget.pending, note="verified")
        with self.assertRaises(RuntimeError):
            self.budget.dispatch(lambda: self.fail())
        other = ClaimBudget("Coffee", 2, RuntimeError, reopened)
        other.preflight()
        for number in (1, 2):
            other.dispatch(Mock(), kind="coffee", mode="daily", level=3)
            self.assertEqual(reopened.pending_records()[0]["detail"]["attempt"], number)
            other.received()
        self.assertEqual(other.confirmed, 2)
        self.assertEqual(len(reopened.snapshot().archives), 3)
        with self.assertRaises(RuntimeError):
            other.dispatch(lambda: self.fail())

    def test_preflight_blocks_both_tasks_before_navigation(self):
        from src.tasks.AutoCardGameTask import AutoCardGameTask
        from src.tasks.AutoCoffeeTask import AutoCoffeeTask

        self.ledger.begin("training")
        for cls in (AutoCoffeeTask, AutoCardGameTask):
            task = cls(Mock(), None)
            task.config = {**task.default_config, "Reward Claim Limit": 1, "Claim Rewards": True}
            task.log_warning = Mock()
            with (patch("src.claim_budget.default_ledger", return_value=self.ledger),
                  patch(f"src.tasks.{cls.__name__}.ensure_ready") as navigate):
                self.assertFalse(task.run())
                navigate.assert_not_called()
        ClaimBudget("Redvine", 0, RuntimeError, self.ledger).preflight()

    def test_peak_and_fast_stop_before_rechallenge(self):
        from src.coffee.engine import CoffeeEngine, CoffeeExit
        from tests.TestCoffeeFeature import FastSession, PeakSession, patch_vision

        for name, cls in (("Fast", FastSession), ("Peak", PeakSession)):
            for limit in (0, 1):
                with self.subTest(mode=name, limit=limit):
                    session = cls()
                    engine = CoffeeEngine(session)
                    engine.claim_budget = ClaimBudget("Coffee", limit, CoffeeExit, self.ledger)
                    with patch_vision(session):
                        if limit:
                            self.assertTrue(engine.run(name))
                        else:
                            with self.assertRaisesRegex(CoffeeExit, "上限"):
                                engine.run(name)
                    self.assertEqual(session.clicks.count((1298, 988)), limit)
                    self.assertNotIn((1213, 988), session.clicks)
                    self.assertFalse(self.ledger.snapshot().blocked)
                    if limit:
                        record = self.ledger.snapshot().archives[-1]
                        self.assertEqual(record["detail"]["mode"], name.lower())
                        self.assertEqual(record["kind"], "coffee")

    def test_redvine_pending_survives_static_loss_page(self):
        session = FakeSession(state_dir=self.path.parent)
        session.set_page([L("领取奖励", 840, 760), L("跳过", 706, 989), L("竞秘失败"),
                          L("重新挑战", 700, 900), L("5/300", 1600, 80)])
        runner = CardGameRunner(session, rewards=True, mode="campaign", max_losses=5)
        runner.claim_budget = ClaimBudget("Redvine", 5, CardGameExit, self.ledger)
        with self.assertRaisesRegex(CardGameExit, "待核记录"):
            runner.run()
        self.assertEqual(session.clicks, [(840.0, 760.0, 0.0)])
        record = PendingChargeLedger(self.path).pending_records()[0]
        self.assertEqual(record["kind"], "red_vine")
        self.assertEqual(record["detail"], {"attempt": 1, "limit": 5, "balance": 5, "travel_passes": 5})

    def test_redvine_receipt_required(self):
        for received in (True, False):
            session = FakeSession(state_dir=self.path.parent)
            reward = page([L("领取奖励", 840, 760), L("跳过", 706, 989), L("5/300", 1600, 80)])
            if received:
                reward["on_click"] = click_transition(page([L("重新挑战", 700, 900), L("退出", 900, 900)]),
                                                      expected=(840.0, 760.0))
            session.set_page(reward)
            runner = CardGameRunner(session, rewards=True, mode="single")
            runner.claim_budget = ClaimBudget("Redvine", 1, CardGameExit, self.ledger)
            if received:
                self.assertEqual("single_done", runner.run())
            else:
                with self.assertRaisesRegex(CardGameExit, "待核"):
                    runner.run()
            self.assertEqual(self.ledger.snapshot().blocked, not received)
            self.assertEqual(len(session.clicks), 1)
