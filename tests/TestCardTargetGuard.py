"""Offline tests for independent-frame target score confirmation."""
import sys
from pathlib import Path
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.cardgame.target_guard import confirmed_target


class TargetGuardTests(unittest.TestCase):
    def test_normal_target_needs_only_one_extra_read(self):
        read = Mock(return_value=1100)
        self.assertEqual(confirmed_target(1100, read, 300, "1100"), 1100)
        self.assertEqual(read.call_count, 1)

    def test_low_impossible_and_missing_first_reads_recover_by_majority(self):
        for wrong in (110, 71100, None):
            with self.subTest(wrong=wrong):
                read = Mock(side_effect=[wrong, 1100, wrong, 1100])
                self.assertEqual(confirmed_target(wrong, read, 300), 1100)
                self.assertEqual(read.call_count, 4)

    def test_persistent_spike_without_full_page_evidence_is_rejected(self):
        read = Mock(return_value=71100)
        self.assertIsNone(confirmed_target(71100, read, 300, "1100"))
        self.assertEqual(read.call_count, 4)

    def test_persistent_spike_with_matching_full_page_evidence_is_accepted(self):
        read = Mock(return_value=71100)
        self.assertEqual(confirmed_target(71100, read, 300, "71100"), 71100)
        self.assertEqual(read.call_count, 4)

    def test_no_majority_is_rejected(self):
        read = Mock(side_effect=[1500, 1500, 1100, None])
        self.assertIsNone(confirmed_target(1100, read, 300))

    def test_real_decline_is_allowed_once_independently_confirmed(self):
        read = Mock(return_value=900)
        self.assertEqual(confirmed_target(900, read, 1100), 900)
        self.assertEqual(read.call_count, 4)

    def test_full_page_disagreement_triggers_reread(self):
        read = Mock(return_value=500)
        self.assertEqual(confirmed_target(500, read, None, "600"), 500)
        self.assertEqual(read.call_count, 4)


if __name__ == "__main__":
    unittest.main()
