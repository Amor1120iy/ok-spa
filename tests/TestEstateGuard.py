import json
import tempfile
import unittest
from pathlib import Path

from src.estate import ESTATE, EstateView
from src.estate_guard import EstateGuard


class TestEstateGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "configs" / "estate-guard.json"
        self.before = EstateView(ESTATE, amount=(33, 0), rate=(1, 0),
                                 balance=(90, 40), available=True)
        self.after = EstateView(ESTATE, amount=(0, 0), rate=(1, 0),
                                balance=(123, 40), cooldown=298)

    def test_missing_file_is_open(self):
        guard = EstateGuard(self.path)
        self.assertIsNone(guard.pending())
        self.assertIsNone(guard.load()["last_verified"])

    def test_arm_persists_before_click_and_blocks_second_arm(self):
        guard = EstateGuard(self.path)
        guard.arm(self.before)
        self.assertEqual(guard.pending()["kind"], "ordinary_income")
        self.assertEqual(guard.pending()["before"]["balance"], [90, 40])
        with self.assertRaises(RuntimeError):
            guard.arm(self.before)
        self.assertFalse(list(self.path.parent.glob("*.tmp")))

    def test_confirm_clears_pending_and_keeps_verified_record(self):
        guard = EstateGuard(self.path)
        guard.arm(self.before)
        guard.confirm(self.before, self.after, "exact receipt")
        self.assertIsNone(guard.pending())
        last = guard.load()["last_verified"]
        self.assertEqual(last["before"]["amount"], [33, 0])
        self.assertEqual(last["after"]["cooldown"], 298)
        self.assertEqual(last["note"], "exact receipt")

    def test_malformed_or_wrong_shape_state_fails_closed(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{not json", encoding="utf-8")
        self.assertEqual(EstateGuard(self.path).pending(), {"invalid": True})
        self.path.write_text(json.dumps(["not", "an", "object"]), encoding="utf-8")
        self.assertEqual(EstateGuard(self.path).pending(), {"invalid": True})
        self.path.write_text(json.dumps({"pending": "oops"}), encoding="utf-8")
        self.assertEqual(EstateGuard(self.path).pending(), {"invalid": True})


if __name__ == "__main__":
    unittest.main()
