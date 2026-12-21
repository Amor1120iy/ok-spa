"""Offline checks for privacy-masked one-click daily failure diagnostics."""
from datetime import datetime
import json
from pathlib import Path
import tempfile
import unittest

import cv2
import numpy as np

from src.daily_diagnostics import save_failure_diagnostic
from src.daily_rewards_reader import HEIGHT, WIDTH
from src.screenshot_diagnostic import parse_region


class TestDailyDiagnostics(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)

    def test_saves_normalized_masked_png_and_sidecar_without_raw_frame(self):
        frame = np.full((1080, 1920, 3), 40, np.uint8)
        cv2.rectangle(frame, (40, 1040), (230, 1078), (255, 255, 255), -1)
        cv2.rectangle(frame, (600, 300), (700, 400), (0, 200, 0), -1)
        moment = datetime(2026, 12, 21, 10, 30, 0, 123456)
        saved = save_failure_diagnostic(
            frame, "roam", code="roam_tier_receipt", error="not confirmed",
            details={"last_page": "double", "observed_pages": ["list", "double"]},
            directory=self.folder, now=moment)
        png = self.folder / Path(saved).name
        sidecar = png.with_suffix(".json")
        self.assertTrue(png.is_file())
        self.assertTrue(sidecar.is_file())
        self.assertEqual(sorted(item.name for item in self.folder.iterdir()),
                         sorted((png.name, sidecar.name)))

        image = cv2.imread(str(png))
        self.assertEqual(image.shape, (HEIGHT, WIDTH, 3))
        # The UID strip is painted black, while unrelated failure-page content
        # remains visible for diagnosis.
        _name, x1, y1, x2, y2 = parse_region("uid")
        left, top = round(x1 * WIDTH), round(y1 * HEIGHT)
        right, bottom = round(x2 * WIDTH), round(y2 * HEIGHT)
        self.assertEqual(int(image[top:bottom, left:right].max()), 0)
        self.assertGreater(int(image[200:270, 400:470].max()), 0)

        metadata = json.loads(sidecar.read_text(encoding="utf-8"))
        self.assertEqual(metadata["schema"], 1)
        self.assertEqual(metadata["section"], "roam")
        self.assertEqual(metadata["failure_code"], "roam_tier_receipt")
        self.assertEqual(metadata["error"], "not confirmed")
        self.assertEqual(metadata["captured_at"], "2026-12-21T10:30:00")
        self.assertEqual(metadata["resolution"], [WIDTH, HEIGHT])
        self.assertEqual(metadata["masks"], ["uid"])
        self.assertEqual(metadata["screenshot"], png.name)
        self.assertEqual(metadata["details"]["last_page"], "double")
        self.assertEqual(metadata["details"]["observed_pages"], ["list", "double"])

    def test_rejects_unknown_frame_and_keeps_user_text_out_of_paths(self):
        with self.assertRaises(ValueError):
            save_failure_diagnostic(np.zeros((10, 10, 3), np.uint8), "mail",
                                    directory=self.folder)
        self.assertEqual(list(self.folder.iterdir()), [])

        frame = np.full((HEIGHT, WIDTH, 3), 80, np.uint8)
        saved = save_failure_diagnostic(
            frame, "../../outside", code="../bad code", error="details",
            directory=self.folder, now=datetime(2026, 12, 21, 10, 31, 0))
        name = Path(saved).name
        self.assertEqual(Path(saved).parent, Path("."))
        self.assertNotIn("..", name)
        self.assertTrue((self.folder / name).is_file())
        self.assertTrue(name.endswith(".png"))


if __name__ == "__main__":
    unittest.main()
