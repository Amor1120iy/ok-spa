from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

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
