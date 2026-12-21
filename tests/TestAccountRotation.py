"""Offline tests for the live login-screen account rotation.

The fake task reproduces only what the real task exposes to this module: OCR
over relative regions, ``click_relative`` and a frame size.  No game, no window
and no credential is involved.
"""

import unittest
from pathlib import Path

from src import account_rotation as rotation
from src.account_switch import (
    AGREEMENT,
    CAPTCHA,
    CLICK_ACCOUNT,
    CONFIRM_SWITCH,
    DONE,
    SAVED_LIST,
    UNKNOWN,
    WORLD,
    RotationSession,
    ScreenObservation,
)
from src.accounts import AccountEntry, AccountState, normalize_entry


class FakeBox:
    def __init__(self, name, x, y, width=200, height=40):
        self.name = name
        self.x = x
        self.y = y
        self.width = width
        self.height = height


class FakeTask:
    """A login screen scripted per region, plus the clicks it received."""

    width = 1920
    height = 1080

    def __init__(self, *, full=(), confirm=(), uid=(), executor=None, raise_on_ocr=False):
        self.regions = {
            (0.0, 0.0, 1.0, 1.0): list(full),
            rotation.CONFIRM_REGION: list(confirm),
            rotation.UID_REGION: list(uid),
        }
        self.clicks = []
        self.raise_on_ocr = raise_on_ocr
        self.executor = executor

    def ocr(self, x=0, y=0, to_x=1, to_y=1, threshold=0, **kwargs):
        if self.raise_on_ocr:
            raise RuntimeError("ocr offline")
        return list(self.regions.get((round(x, 3), round(y, 3), round(to_x, 3), round(to_y, 3)), ()))

    def click_relative(self, x, y, after_sleep=0, **kwargs):
        self.clicks.append((x, y, after_sleep))


def item(label="主号", prefix="138", suffix="5678", uid="123456789"):
    return normalize_entry({
        "label": label, "phone_prefix": prefix, "phone_suffix": suffix, "uid": uid,
    })


def phone_box(prefix="138", suffix="5678"):
    return FakeBox(f"{prefix}****{suffix}", 600, 500, 320, 44)


class MaskTests(unittest.TestCase):
    def test_mask_matches_the_entry_phone(self):
        self.assertEqual(rotation.mask_of(item()), "138****5678")

    def test_phone_pair_reads_the_ocr_text(self):
        self.assertEqual(rotation._phone_pair("138****5678"), ("138", "5678"))
        self.assertEqual(rotation._phone_pair("138 ＊＊＊＊ 5678"), ("138", "5678"))
        self.assertIsNone(rotation._phone_pair("13812345678"))

    def test_find_account_box_matches_the_pair(self):
        texts = [("139****1111", FakeBox("a", 10, 10)), ("138****5678", FakeBox("b", 20, 20))]
        self.assertEqual(rotation.find_account_box(texts, item()).name, "b")

    def test_find_account_box_ignores_another_account(self):
        self.assertIsNone(rotation.find_account_box([("139****1111", FakeBox("a", 0, 0))], item()))

    def test_find_confirm_box_reads_a_button(self):
        texts = [("取消", FakeBox("a", 0, 0)), ("确认切换", FakeBox("b", 5, 5))]
        self.assertEqual(rotation.find_confirm_box(texts).name, "b")
        self.assertIsNone(rotation.find_confirm_box([("取消", FakeBox("a", 0, 0))]))

    def test_read_uid_text_accepts_masked_and_plain(self):
        self.assertEqual(rotation.read_uid_text([("UID: 12***89", FakeBox("u", 0, 0))]), "12***89")
        self.assertEqual(rotation.read_uid_text([("UID 123456789", FakeBox("u", 0, 0))]), "123456789")
        self.assertEqual(rotation.read_uid_text([("没有", FakeBox("u", 0, 0))]), "")


class ObserveTests(unittest.TestCase):
    def test_world_is_detected_from_the_uid_region(self):
        task = FakeTask(uid=[FakeBox("UID: 12***89", 40, 1060)])
        self.assertEqual(rotation.observe(task).kind, WORLD)
        self.assertEqual(rotation.observe(task).uid, "12***89")

    def test_captcha_beats_everything_else(self):
        task = FakeTask(full=[phone_box(), FakeBox("请输入验证码", 800, 600)])
        self.assertEqual(rotation.observe(task).kind, CAPTCHA)

    def test_agreement_is_reported(self):
        task = FakeTask(full=[phone_box(), FakeBox("我已阅读并同意 用户协议", 800, 700)])
        self.assertEqual(rotation.observe(task).kind, AGREEMENT)

    def test_confirm_dialog_wins_over_the_list(self):
        task = FakeTask(full=[phone_box()], confirm=[FakeBox("确认", 900, 700)])
        self.assertEqual(rotation.observe(task).kind, "confirm")

    def test_saved_list_reads_every_phone(self):
        task = FakeTask(full=[phone_box(), phone_box("139", "1111")])
        observation = rotation.observe(task)
        self.assertEqual(observation.kind, SAVED_LIST)
        self.assertEqual(observation.accounts, (("138", "5678"), ("139", "1111")))

    def test_blank_screen_is_unknown(self):
        self.assertEqual(rotation.observe(FakeTask()).kind, UNKNOWN)

    def test_ocr_failure_is_unknown(self):
        self.assertEqual(rotation.observe(FakeTask(raise_on_ocr=True)).kind, UNKNOWN)


class ClickTests(unittest.TestCase):
    def test_click_uses_the_box_centre(self):
        task = FakeTask(full=[phone_box()])
        session = RotationSession(AccountState((item(),), True, ("主号",)))
        driver = rotation.make_driver(task, session)
        decision = driver.advance()
        self.assertEqual(decision.action, CLICK_ACCOUNT)
        self.assertEqual(len(task.clicks), 1)
        x, y, after = task.clicks[0]
        self.assertAlmostEqual(x, (600 + 320 / 2) / 1920, places=3)
        self.assertAlmostEqual(y, (500 + 44 / 2) / 1080, places=3)
        self.assertEqual(after, 0.2)

    def test_missing_box_does_not_click(self):
        task = FakeTask(full=[])
        session = RotationSession(AccountState((item(),), True, ("主号",)))
        driver = rotation.make_driver(task, session)
        self.assertTrue(driver.advance().stopped)
        self.assertEqual(task.clicks, [])

    def test_confirm_click_happens_on_the_dialog(self):
        # The dialog must appear only after the list was clicked; a dialog on
        # the first frame is a stop, which test_confirm_before_click_stops
        # covers.
        task = FakeTask(full=[phone_box()])
        session = RotationSession(AccountState((item(),), True, ("主号",)))
        driver = rotation.make_driver(task, session)
        seen = []
        # First frame: the list, so the click is on the account.
        seen.append(driver.advance().action)
        # Second frame: the dialog, so the click is on confirm.
        task.regions[rotation.CONFIRM_REGION] = [FakeBox("确认", 900, 700, 120, 40)]
        seen.append(driver.advance().action)
        self.assertEqual(seen, [CLICK_ACCOUNT, CONFIRM_SWITCH])
        self.assertEqual(len(task.clicks), 2)

    def test_confirm_before_click_stops(self):
        task = FakeTask(full=[phone_box()], confirm=[FakeBox("确认", 900, 700, 120, 40)])
        session = RotationSession(AccountState((item(),), True, ("主号",)))
        decision = rotation.make_driver(task, session).advance()
        self.assertTrue(decision.stopped)
        self.assertEqual(task.clicks, [])


class _FakeTaskWithConfig:
    def __init__(self, config):
        self.config = config


class _FakeExecutor:
    def __init__(self, tasks):
        self._tasks = tasks

    def get_all_tasks(self):
        return self._tasks


class ApplyTests(unittest.TestCase):
    def test_only_tasks_declaring_the_keys_are_touched(self):
        from src import accounts

        declaring = {accounts.PROFILE_KEY: "A", accounts.GOAL_MODE_KEY: False, accounts.GOALS_KEY: ""}
        untouched = {"Match Threshold": 0.8}
        executor = _FakeExecutor([_FakeTaskWithConfig(declaring), _FakeTaskWithConfig(untouched)])
        written = rotation.apply_to_tasks(executor, normalize_entry({
            "label": "主号", "phone_prefix": "138", "phone_suffix": "5678",
            "uid": "123456789", "profile": "B", "goals": "coin=30",
        }))
        self.assertEqual(len(written), 1)
        self.assertEqual(declaring[accounts.PROFILE_KEY], "B")
        self.assertEqual(declaring[accounts.GOALS_KEY], "coin=30")
        self.assertIs(declaring[accounts.GOAL_MODE_KEY], True)
        self.assertEqual(untouched, {"Match Threshold": 0.8})

    def test_executor_without_registry_is_harmless(self):
        self.assertEqual(rotation.apply_to_tasks(None, item()), [])


class LoginRotationTests(unittest.TestCase):
    def state(self, enabled=True):
        return AccountState((item(),), enabled, ("主号",))

    def test_advance_returns_none_while_in_progress(self):
        task = FakeTask(full=[phone_box()])
        session = rotation.LoginRotation(self.state())
        session.driver = rotation.make_driver(task, session.session)
        self.assertIsNone(session.advance(task))
        self.assertEqual(len(task.clicks), 1)
        self.assertFalse(session.done)

    def test_advance_reports_a_stop_and_remembers_it(self):
        task = FakeTask(full=[FakeBox("请输入验证码", 800, 600)])
        session = rotation.LoginRotation(self.state())
        decision = session.advance(task)
        self.assertTrue(decision.stopped)
        self.assertIn("验证码", session.last_stop)

    def test_missing_ledger_does_not_block_a_clean_state(self):
        original = rotation.default_ledger

        def boom():
            raise OSError("no config folder")

        rotation.default_ledger = boom
        try:
            session = rotation.LoginRotation(self.state(), ledger=None)
            task = FakeTask(full=[phone_box()])
            self.assertIsNone(session.advance(task))
        finally:
            rotation.default_ledger = original

    def test_disabled_book_returns_none(self):
        class Book:
            def load(self):
                return AccountState((item(),), False, ("主号",))

        self.assertIsNone(rotation.LoginRotation.from_disk(book=Book()))

    def test_empty_book_returns_none(self):
        class Book:
            def load(self):
                return AccountState((), True, ())

        self.assertIsNone(rotation.LoginRotation.from_disk(book=Book()))

    def test_done_applies_the_account_to_the_executor(self):
        from src import accounts

        config = {accounts.PROFILE_KEY: "A", accounts.GOAL_MODE_KEY: False, accounts.GOALS_KEY: ""}
        executor = _FakeExecutor([_FakeTaskWithConfig(config)])
        session = rotation.LoginRotation(self.state())
        session.session.phase = "confirmed"
        session.session.current = item()
        session.driver = type("Driver", (), {"advance": lambda self: type(
            "Decision", (), {"action": DONE, "stopped": False, "entry": item()}
        )})()
        task = FakeTask(executor=executor)
        decision = session.advance(task)
        self.assertEqual(decision.action, DONE)
        self.assertTrue(session.done)
        self.assertEqual(config[accounts.PROFILE_KEY], "A")


if __name__ == "__main__":
    unittest.main()
