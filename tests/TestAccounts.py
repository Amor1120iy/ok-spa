"""Offline tests for the optional saved-login account rotation.

Nothing here touches the game, the network or a real credential: the entry book
is a temporary JSON file and the screen reader is a scripted fake.
"""

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from src import accounts
from src.account_switch import (
    CLICK_ACCOUNT,
    CONFIRM_SWITCH,
    DONE,
    MAX_STEPS,
    PHASE_CLICKED,
    PHASE_CONFIRMED,
    STOP,
    RotationDriver,
    RotationSession,
    ScreenObservation,
    plan_steps,
)
from src.accounts import AccountBook, AccountEntry, AccountError, AccountState


def entry(label="主号", prefix="138", suffix="5678", uid="123456789", **kw):
    return accounts.normalize_entry({
        "label": label, "phone_prefix": prefix, "phone_suffix": suffix, "uid": uid, **kw,
    })


class FakeLedger:
    def __init__(self, pending=None, corrupt=False, error=None):
        self.pending = pending or ()
        self.corrupt = corrupt
        self.error = error

    def snapshot(self):
        if self.error:
            raise self.error
        return SimpleSnapshot(self.pending, self.corrupt)


class SimpleSnapshot:
    def __init__(self, pending, corrupt):
        self.pending = tuple(pending)
        self.corrupt = corrupt


class AccountsBookTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "accounts.json"

    def tearDown(self):
        self.dir.cleanup()

    def test_missing_file_is_an_empty_disabled_state(self):
        state = AccountBook(self.path).load()
        self.assertEqual(state.entries, ())
        self.assertFalse(state.enabled)
        self.assertEqual(state.warning, "")

    def test_save_and_load_roundtrip_keeps_order_and_flags(self):
        book = AccountBook(self.path)
        first, second = entry(), entry(label="小号", prefix="139", suffix="1234", uid="987654321")
        book.save([first, second], enabled=True, rotation=[second.label, first.label])
        state = AccountBook(self.path).load()
        self.assertTrue(state.enabled)
        self.assertEqual([item.label for item in state.entries], ["主号", "小号"])
        self.assertEqual([item.label for item in state.order()], ["小号", "主号"])

    def test_corrupt_json_is_backed_up_and_reported(self):
        self.path.write_text("{ this is not json", encoding="utf-8")
        state = AccountBook(self.path).load()
        self.assertEqual(state.entries, ())
        self.assertEqual(state.warning, "corrupt")
        backups = list(Path(self.dir.name).glob("accounts.corrupt-*.json"))
        self.assertEqual(len(backups), 1)

    def test_unknown_version_is_invalid(self):
        self.path.write_text(json.dumps({"version": 99, "accounts": []}), encoding="utf-8")
        self.assertEqual(AccountBook(self.path).load().warning, "invalid")

    def test_a_string_false_is_not_an_enabled_rotation(self):
        self.path.write_text(json.dumps({
            "version": 1, "enabled": "false", "entries": [], "rotation": [],
        }), encoding="utf-8")
        self.assertFalse(AccountBook(self.path).load().enabled)
        self.path.write_text(json.dumps({
            "version": 1, "enabled": "true", "entries": [], "rotation": [],
        }), encoding="utf-8")
        self.assertTrue(AccountBook(self.path).load().enabled)

    def test_non_list_entries_are_invalid_not_an_exception(self):
        for payload in ({"entries": {"label": "主号"}}, {"entries": "abc"}, {"entries": 5}):
            self.path.write_text(json.dumps({"version": 1, **payload}), encoding="utf-8")
            state = AccountBook(self.path).load()
            self.assertEqual(state.entries, ())
            self.assertEqual(state.warning, "invalid")
            self.assertFalse(state.enabled)

    def test_save_rejects_duplicates(self):
        book = AccountBook(self.path)
        with self.assertRaises(AccountError):
            book.save([entry(), entry()])


class EntryTests(unittest.TestCase):
    def test_uid_is_masked_and_never_stored_whole(self):
        item = entry(uid="123456789")
        self.assertEqual(item.uid, "12***89")
        self.assertNotIn("123456789", json.dumps(accounts.payload_of(item)))

    def test_already_masked_uid_is_kept(self):
        self.assertEqual(entry(uid="12***89").uid, "12***89")

    def test_phone_is_masked(self):
        self.assertEqual(entry().phone, "138****5678")

    def test_short_uid_is_rejected(self):
        with self.assertRaises(AccountError):
            entry(uid="12345")

    def test_bad_digits_are_rejected(self):
        with self.assertRaises(AccountError):
            entry(prefix="138a")
        with self.assertRaises(AccountError):
            entry(suffix="567")

    def test_duplicate_phone_and_uid_are_rejected(self):
        first = entry()
        with self.assertRaises(AccountError):
            accounts.validate_entries([first, entry(label="另一个")])
        with self.assertRaises(AccountError):
            accounts.validate_entries([first, entry(label="另一个", suffix="9999")])

    def test_empty_label_is_rejected(self):
        with self.assertRaises(AccountError):
            entry(label="   ")


class ApplyAccountTests(unittest.TestCase):
    def test_writes_only_declared_keys(self):
        config = {
            accounts.PROFILE_KEY: "A",
            accounts.GOAL_MODE_KEY: "off",
            accounts.GOALS_KEY: "",
        }
        item = entry(profile="B", goals="coin=30", inventory="")
        written = accounts.apply_account(config, item)
        self.assertEqual(config[accounts.PROFILE_KEY], "B")
        self.assertIs(config[accounts.GOAL_MODE_KEY], True)
        self.assertEqual(config[accounts.GOALS_KEY], "coin=30")
        self.assertEqual(set(written), {accounts.PROFILE_KEY, accounts.GOAL_MODE_KEY, accounts.GOALS_KEY})

    def test_undeclared_keys_are_left_alone(self):
        config = {"Some Other Key": 1}
        written = accounts.apply_account(config, entry())
        self.assertEqual(written, ())
        self.assertEqual(config, {"Some Other Key": 1})

    def test_empty_goals_clear_the_previous_owner_targets(self):
        config = {accounts.GOAL_MODE_KEY: "on", accounts.GOALS_KEY: "coin=30"}
        accounts.apply_account(config, entry(goals=""))
        self.assertIs(config[accounts.GOAL_MODE_KEY], False)
        self.assertEqual(config[accounts.GOALS_KEY], "")


class SessionTests(unittest.TestCase):
    def session(self, *, enabled=True, entries=None, ledger=None):
        entries = entries or [entry()]
        state = AccountState(tuple(entries), enabled, tuple(item.label for item in entries))
        return RotationSession(state, ledger=ledger)

    def test_disabled_rotation_stops_immediately(self):
        decision = self.session(enabled=False).step(ScreenObservation("world"))
        self.assertEqual(decision.action, STOP)
        self.assertIn("未启用", decision.reason)

    def test_empty_book_stops(self):
        state = AccountState((), True, ())
        self.assertEqual(RotationSession(state).step(ScreenObservation("world")).action, STOP)

    def test_full_success_path(self):
        session = self.session()
        self.assertEqual(session.step(ScreenObservation("saved_list", (("138", "5678"),))).action, CLICK_ACCOUNT)
        self.assertEqual(session.phase, PHASE_CLICKED)
        self.assertEqual(session.step(ScreenObservation("confirm")).action, CONFIRM_SWITCH)
        self.assertEqual(session.phase, PHASE_CONFIRMED)
        decision = session.step(ScreenObservation("world", uid="12***89"))
        self.assertEqual(decision.action, DONE)
        self.assertEqual(decision.entry.label, "主号")

    def test_account_missing_from_list_stops(self):
        decision = self.session().step(ScreenObservation("saved_list", (("139", "1234"),)))
        self.assertEqual(decision.action, STOP)
        self.assertIn("登录列表", decision.reason)

    def test_empty_list_stops(self):
        decision = self.session().step(ScreenObservation("saved_list", ()))
        self.assertEqual(decision.action, STOP)

    def test_captcha_stops(self):
        self.assertIn("验证码", self.session().step(ScreenObservation("captcha")).reason)

    def test_agreement_stops(self):
        self.assertIn("协议", self.session().step(ScreenObservation("agreement")).reason)

    def test_unknown_screen_stops(self):
        self.assertEqual(self.session().step(ScreenObservation("blurry")).action, STOP)

    def test_confirm_without_click_stops(self):
        decision = self.session().step(ScreenObservation("confirm"))
        self.assertEqual(decision.action, STOP)
        self.assertIn("弹窗", decision.reason)

    def test_world_without_confirm_stops(self):
        self.assertEqual(self.session().step(ScreenObservation("world", uid="12***89")).action, STOP)

    def test_uid_mismatch_stops(self):
        session = self.session()
        session.step(ScreenObservation("saved_list", (("138", "5678"),)))
        session.step(ScreenObservation("confirm"))
        decision = session.step(ScreenObservation("world", uid="99***11"))
        self.assertEqual(decision.action, STOP)
        self.assertIn("UID", decision.reason)

    def test_missing_uid_stops(self):
        session = self.session()
        session.step(ScreenObservation("saved_list", (("138", "5678"),)))
        session.step(ScreenObservation("confirm"))
        self.assertEqual(session.step(ScreenObservation("world")).action, STOP)

    def test_apply_requires_a_verified_switch(self):
        session = self.session()
        config = {accounts.PROFILE_KEY: "A"}
        self.assertEqual(session.apply(config).action, STOP)
        self.assertEqual(config[accounts.PROFILE_KEY], "A")

    def test_apply_after_done_writes_the_owner_metadata(self):
        session = self.session()
        session.step(ScreenObservation("saved_list", (("138", "5678"),)))
        session.step(ScreenObservation("confirm"))
        session.step(ScreenObservation("world", uid="12***89"))
        config = {accounts.PROFILE_KEY: "A"}
        decision = session.apply(config)
        self.assertEqual(decision.action, DONE)
        self.assertEqual(config[accounts.PROFILE_KEY], "A")
        # The entry itself carries the owner metadata, so a profile with a value
        # is written through unchanged.
        self.assertIn("主号", decision.reason)

    def test_pending_ledger_blocks_every_switch(self):
        session = self.session(ledger=FakeLedger(pending=[{"id": "x"}]))
        decision = session.step(ScreenObservation("saved_list", (("138", "5678"),)))
        self.assertEqual(decision.action, STOP)
        self.assertIn("扣费", decision.reason)

    def test_corrupt_ledger_blocks(self):
        session = self.session(ledger=FakeLedger(corrupt=True))
        self.assertEqual(session.step(ScreenObservation("saved_list")).action, STOP)

    def test_unreadable_ledger_blocks(self):
        session = self.session(ledger=FakeLedger(error=OSError("boom")))
        self.assertIn("无法读取", session.step(ScreenObservation("saved_list")).reason)

    def test_clean_ledger_allows_the_switch(self):
        session = self.session(ledger=FakeLedger())
        self.assertEqual(session.step(ScreenObservation("saved_list", (("138", "5678"),))).action, CLICK_ACCOUNT)

    def test_next_account_advances_and_resets_phase(self):
        session = self.session(entries=[entry(), entry(label="小号", prefix="139", suffix="1234", uid="987654321")])
        session.step(ScreenObservation("saved_list", (("138", "5678"),)))
        self.assertEqual(session.phase, PHASE_CLICKED)
        self.assertEqual(session.next_account().label, "小号")
        self.assertEqual(session.phase, "idle")
        self.assertIsNone(session.next_account())

    def test_plan_steps_is_empty_when_disabled(self):
        state = AccountState((entry(),), False, ())
        self.assertEqual(plan_steps(state), ())
        enabled = AccountState((entry(),), True, ())
        self.assertEqual([item.label for item in plan_steps(enabled)], ["主号"])


class DriverTests(unittest.TestCase):
    def session(self, entries=None, ledger=None):
        entries = entries or [entry()]
        state = AccountState(tuple(entries), True, tuple(item.label for item in entries))
        return RotationSession(state, ledger=ledger)

    def test_driver_walks_three_screens_to_done(self):
        observations = [
            ScreenObservation("saved_list", (("138", "5678"),)),
            ScreenObservation("confirm"),
            ScreenObservation("world", uid="12***89"),
        ]
        clicks, confirms = [], []
        driver = RotationDriver(
            self.session(),
            observe=lambda: observations.pop(0),
            click_account=lambda item: clicks.append(item.label) or True,
            confirm=lambda item: confirms.append(item.label) or True,
        )
        decision = driver.run()
        self.assertEqual(decision.action, DONE)
        self.assertEqual(clicks, ["主号"])
        self.assertEqual(confirms, ["主号"])
        self.assertEqual([item.action for item in driver.decisions][:3], [CLICK_ACCOUNT, CONFIRM_SWITCH, DONE])

    def test_failed_click_stops(self):
        driver = RotationDriver(
            self.session(),
            observe=lambda: ScreenObservation("saved_list", (("138", "5678"),)),
            click_account=lambda item: False,
            confirm=lambda item: True,
        )
        decision = driver.run()
        self.assertEqual(decision.action, STOP)
        self.assertIn("点击", decision.reason)

    def test_click_exception_stops(self):
        def boom(item):
            raise RuntimeError("input refused")

        driver = RotationDriver(
            self.session(),
            observe=lambda: ScreenObservation("saved_list", (("138", "5678"),)),
            click_account=boom,
            confirm=lambda item: True,
        )
        self.assertEqual(driver.run().action, STOP)
        self.assertIn("input refused", driver.error)

    def test_failed_confirm_stops(self):
        observations = [
            ScreenObservation("saved_list", (("138", "5678"),)),
            ScreenObservation("confirm"),
        ]
        driver = RotationDriver(
            self.session(),
            observe=lambda: observations.pop(0),
            click_account=lambda item: True,
            confirm=lambda item: False,
        )
        self.assertEqual(driver.run().action, STOP)

    def test_observe_exception_stops(self):
        driver = RotationDriver(
            self.session(),
            observe=lambda: (_ for _ in ()).throw(OSError("no frame")),
            click_account=lambda item: True,
            confirm=lambda item: True,
        )
        decision = driver.run()
        self.assertEqual(decision.action, STOP)
        self.assertIn("no frame", decision.reason)

    def test_step_budget_stops_a_stuck_screen(self):
        driver = RotationDriver(
            self.session(),
            observe=lambda: ScreenObservation("saved_list", (("138", "5678"),)),
            click_account=lambda item: True,
            confirm=lambda item: True,
            max_steps=3,
        )
        decision = driver.run()
        self.assertEqual(decision.action, STOP)
        self.assertIn("上限", decision.reason)
        self.assertEqual(MAX_STEPS, 24)


class AccountsPageTest(unittest.TestCase):
    def test_page_builds_offscreen_without_a_real_accounts_file(self):
        # AccountsPage is a custom tab created when the main window starts; it
        # used to reference a content widget its base class never provides.
        # Run Qt in a child process: ok-script's theme singleton cannot be
        # rebuilt in-process after the QApplication is destroyed.
        script = textwrap.dedent("""\
            import tempfile
            from pathlib import Path
            from unittest.mock import patch
            from PySide6.QtWidgets import QApplication
            from src import accounts
            from src.accounts_page import AccountsPage

            app = QApplication([])
            book = accounts.AccountBook(Path(tempfile.mkdtemp()) / "accounts.json")
            with patch.object(accounts, "AccountBook", return_value=book):
                page = AccountsPage()
            try:
                assert page.table.columnCount() == 5, page.table.columnCount()
                assert page.table.rowCount() == 0, page.table.rowCount()
                assert page.save_button.parent() is page.content
                assert page.status_label.parent() is page.content
                assert page.status_label.text() == "", page.status_label.text()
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
