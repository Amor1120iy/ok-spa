"""Offline guard for the repository-level CodeRabbit configuration."""

from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / ".coderabbit.yaml"


class CodeRabbitConfigTest(unittest.TestCase):
    """The file is parsed by CodeRabbit; a typo silently drops a setting."""

    @classmethod
    def setUpClass(cls):
        cls.raw = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))

    def test_uses_v3_and_chinese_output(self):
        self.assertEqual(self.raw.get("version"), 3)
        self.assertEqual(self.raw.get("language"), "zh-CN")
        self.assertTrue(set(self.raw).issubset({"version", "language", "inheritance", "reviews", "fun"}))
        self.assertIn(
            self.raw["reviews"]["behavior"]["profile"],
            {"quiet", "chill", "assertive"},
        )

    def test_auto_approval_stays_conservative(self):
        approvals = self.raw["reviews"]["behavior"]["auto_approvals"]
        self.assertTrue(approvals["enabled"])
        self.assertEqual(approvals["min_blocking_severity"], "major")
        self.assertEqual(approvals["max_merge_risk"], "low")
        self.assertEqual(approvals["max_security_risk"], "low")
        self.assertFalse(approvals["allow_author_approval"])
        self.assertFalse(approvals["approve_on_skipped_review"])
        withheld = set()
        for override in approvals["overrides"]:
            self.assertIs(override.get("enabled"), False)
            withheld.update(override.get("paths", []))
        self.assertIn("src/**", withheld)
        self.assertIn(".github/**", withheld)

    def test_filters_skip_generated_and_binary_files(self):
        filters = self.raw["reviews"]["behavior"]["path_filters"]
        for pattern in ("!**/*.mo", "!**/*.png", "!**/*.ico"):
            self.assertIn(pattern, filters)

    def test_guideline_documents_exist_for_every_scope(self):
        guidelines = self.raw["reviews"]["behavior"]["code_guidelines"]
        self.assertTrue(guidelines["enabled"])
        patterns = guidelines["filePatterns"]
        self.assertIn("AGENTS.md", patterns)
        scoped = [entry for entry in patterns if isinstance(entry, dict)]
        self.assertEqual(len(scoped), 4)
        for entry in scoped:
            self.assertTrue(entry["files"])
            self.assertTrue(entry["applyTo"])
            for name in entry["files"].split(","):
                path = ROOT / name.strip()
                self.assertTrue(path.is_file(), path)
                self.assertGreater(path.stat().st_size, 0, path)

    def test_summary_goes_to_pr_description_with_instructions(self):
        summary = self.raw["reviews"]["output"]["summary"]
        self.assertEqual(summary["placement"], "description")
        self.assertIn("实机", summary["instructions"])


if __name__ == "__main__":
    unittest.main()
