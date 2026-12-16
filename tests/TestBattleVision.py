import unittest
from pathlib import Path

import cv2
import numpy as np

from src.battle_vision import (
    DEFAULT_PROMPT_REGION,
    LEGACY_PROMPT_REGION,
    find_combat_hud,
    find_dodge_prompt,
    find_locked_marker,
    find_pending_marker,
    find_prompt,
    find_resolve_prompt,
    prompt_region_from_config,
)


IMAGES = Path(__file__).resolve().parent / "images"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _read(name):
    frame = cv2.imread(str(IMAGES / name), cv2.IMREAD_COLOR)
    if frame is None:
        raise FileNotFoundError(IMAGES / name)
    return frame


def _read_fixture(name):
    frame = cv2.imread(str(FIXTURES / name), cv2.IMREAD_COLOR)
    if frame is None:
        raise FileNotFoundError(FIXTURES / name)
    return frame


class TestBattleVision(unittest.TestCase):
    def test_resolve_prompt_survives_compressed_video_capture(self):
        # A frame from the player's 1920x1080 QQ recording.  The old tight
        # high-pass scored this visible prompt at about 0.59, just under the
        # unchanged 0.60 threshold, so AutoResolveTask never clicked.
        frame = _read_fixture("recorded_resolve_1920x1080.jpg")
        found = find_resolve_prompt(frame)
        self.assertIsNotNone(found)
        self.assertEqual(found.kind, "resolve")
        self.assertEqual((found.frame_width, found.frame_height), (1920, 1080))
        self.assertGreater(found.confidence, 0.65)
        self.assertEqual((found.x, found.y, found.width, found.height), (940, 690, 47, 61))
        self.assertIsNone(find_dodge_prompt(frame))

    def test_blank_and_red_frames_have_no_target(self):
        blank = np.zeros((300, 400, 3), dtype=np.uint8)
        self.assertIsNone(find_locked_marker(blank))
        self.assertIsNone(find_pending_marker(blank))
        self.assertIsNone(find_locked_marker(None))
        self.assertIsNone(find_pending_marker(None))
        self.assertIsNone(find_locked_marker(np.zeros((0, 0, 3), dtype=np.uint8)))
        red_hud = blank.copy()
        cv2.circle(red_hud, (200, 150), 14, (0, 0, 255), -1)
        self.assertIsNone(find_locked_marker(red_hud))
        self.assertIsNone(find_pending_marker(red_hud))

    def test_pending_screenshot_has_icon_but_never_a_confirmed_lock(self):
        frame = _read("auto_battle_pending.png")
        self.assertIsNone(find_locked_marker(frame))
        marker = find_pending_marker(frame)
        self.assertIsNotNone(marker)
        self.assertGreater(marker.confidence, 0.70)
        self.assertEqual((marker.frame_width, marker.frame_height), (2304, 1440))
        # The annotated pending-target box is (674, 536, 48, 44); the clean
        # 20x20 pending-dot template is centred on the same icon at (701, 556).
        self.assertAlmostEqual(marker.center_x, 701 / 2304, places=4)
        self.assertAlmostEqual(marker.center_y, 556 / 1440, places=4)

    def test_small_neutral_dot_on_enemy_is_detected_for_auto_lock(self):
        # Regression frame reported by the player: the old 48x48 background-
        # heavy template missed this clean, small white dot at (1004, 685).
        frame = _read("auto_battle_pending_dot.png")
        self.assertIsNone(find_locked_marker(frame))
        marker = find_pending_marker(frame)
        self.assertIsNotNone(marker)
        self.assertGreater(marker.confidence, 0.90)
        self.assertEqual((marker.frame_width, marker.frame_height), (2304, 1440))
        self.assertAlmostEqual(marker.center_x, 1004 / 2304, places=4)
        self.assertAlmostEqual(marker.center_y, 685 / 1440, places=4)
        self.assertEqual((marker.x, marker.y, marker.width, marker.height), (994, 675, 20, 20))

    def test_locked_screenshot_needs_reticle_not_the_pending_icon(self):
        frame = _read("auto_battle_locked.png")
        self.assertIsNone(find_pending_marker(frame))
        marker = find_locked_marker(frame)
        self.assertIsNotNone(marker)
        self.assertGreater(marker.confidence, 0.90)
        self.assertEqual((marker.x, marker.y, marker.width, marker.height), (808, 524, 42, 46))
        self.assertAlmostEqual(marker.center_x, 829 / 2304, places=4)
        self.assertAlmostEqual(marker.center_y, 547 / 1440, places=4)

    def test_unrelated_screens_do_not_trigger_lock_or_pending(self):
        for name in ("login_screen.png", "main.png", "resolve_prompt.png", "dodge_prompt.png",
                     "exit_confirm_dialog.png", "exploration_hud_16x9.png",
                     "skip_story_screen_16x9.png"):
            with self.subTest(name=name):
                frame = _read(name)
                self.assertIsNone(find_locked_marker(frame))
                self.assertIsNone(find_pending_marker(frame))

    def test_native_sixteen_by_nine_locked_and_pending_captures(self):
        locked_boxes = {
            "combat_16x9_locked_a.png": (809, 480, 49, 50),
            "combat_16x9_locked_b.png": (938, 432, 55, 53),
        }
        new_captures = (
            "combat_16x9_resolve_a.png",
            "combat_16x9_dodge_a.png",
            "combat_16x9_dodge_b.png",
            "combat_16x9_pending_resolve.png",
            "combat_16x9_locked_a.png",
            "combat_16x9_locked_b.png",
            "exploration_hud_16x9.png",
            "skip_story_screen_16x9.png",
        )
        for name in new_captures:
            with self.subTest(name=name, detector="locked"):
                frame = _read(name)
                marker = find_locked_marker(frame)
                if name in locked_boxes:
                    self.assertIsNotNone(marker)
                    self.assertGreater(marker.confidence, 0.95)
                    self.assertEqual((marker.frame_width, marker.frame_height), (1920, 1080))
                    self.assertEqual((marker.x, marker.y, marker.width, marker.height),
                                     locked_boxes[name])
                else:
                    self.assertIsNone(marker)

        pending_boxes = {
            "combat_16x9_resolve_a.png": (1078, 417, 20, 20),
            "combat_16x9_pending_resolve.png": (896, 522, 20, 20),
        }
        for name in new_captures:
            with self.subTest(name=name, detector="pending"):
                if name not in pending_boxes and name in (
                        "combat_16x9_dodge_a.png", "combat_16x9_dodge_b.png"):
                    # Two dodge captures also contain an in-world small dot;
                    # their annotated assertions live in the prompt test.
                    continue
                frame = _read(name)
                marker = find_pending_marker(frame)
                if name in pending_boxes:
                    self.assertIsNotNone(marker)
                    self.assertGreater(marker.confidence, 0.95)
                    self.assertEqual((marker.frame_width, marker.frame_height), (1920, 1080))
                    self.assertEqual((marker.x, marker.y, marker.width, marker.height),
                                     pending_boxes[name])
                else:
                    self.assertIsNone(marker)

    def test_native_sixteen_by_nine_resolve_and_dodge_captures(self):
        expected = {
            "combat_16x9_resolve_a.png": ("resolve", (930, 682, 58, 79)),
            "combat_16x9_dodge_a.png": ("dodge", (915, 685, 92, 64)),
            "combat_16x9_dodge_b.png": ("dodge", (923, 679, 78, 76)),
            "combat_16x9_pending_resolve.png": ("resolve", (940, 690, 47, 61)),
            "combat_16x9_locked_a.png": ("resolve", (940, 690, 47, 61)),
            "combat_16x9_locked_b.png": ("resolve", (936, 681, 52, 75)),
        }
        for name in (*expected, "exploration_hud_16x9.png", "skip_story_screen_16x9.png"):
            frame = _read(name)
            expected_kind, expected_box = expected.get(name, (None, None))
            for kind, finder in (("resolve", find_resolve_prompt), ("dodge", find_dodge_prompt)):
                with self.subTest(name=name, kind=kind):
                    found = finder(frame)
                    if kind == expected_kind:
                        self.assertIsNotNone(found)
                        self.assertEqual(found.kind, kind)
                        self.assertGreater(found.confidence, 0.95)
                        self.assertEqual((found.frame_width, found.frame_height), (1920, 1080))
                        self.assertEqual((found.x, found.y, found.width, found.height), expected_box)
                    else:
                        self.assertIsNone(found)

    def test_sixteen_by_nine_profile_survives_720p_downscale(self):
        locked = {
            "combat_16x9_locked_a.png": (539, 320, 33, 33),
            "combat_16x9_locked_b.png": (626, 288, 37, 36),
        }
        prompt_boxes = {
            "combat_16x9_resolve_a.png": ("resolve", (620, 454, 39, 53)),
            "combat_16x9_dodge_a.png": ("dodge", (610, 457, 61, 43)),
            "combat_16x9_dodge_b.png": ("dodge", (616, 453, 52, 51)),
            "combat_16x9_pending_resolve.png": ("resolve", (627, 460, 31, 41)),
            "combat_16x9_locked_a.png": ("resolve", (627, 460, 31, 41)),
            "combat_16x9_locked_b.png": ("resolve", (624, 454, 35, 50)),
        }
        frames = {
            name: cv2.resize(_read(name), (1280, 720), interpolation=cv2.INTER_AREA)
            for name in (
                "combat_16x9_resolve_a.png", "combat_16x9_dodge_a.png",
                "combat_16x9_dodge_b.png", "combat_16x9_pending_resolve.png",
                "combat_16x9_locked_a.png", "combat_16x9_locked_b.png",
                "exploration_hud_16x9.png", "skip_story_screen_16x9.png",
            )
        }
        for name, frame in frames.items():
            with self.subTest(name=name, detector="locked"):
                marker = find_locked_marker(frame)
                if name in locked:
                    self.assertIsNotNone(marker)
                    self.assertGreater(marker.confidence, 0.80)
                    self.assertEqual((marker.frame_width, marker.frame_height), (1280, 720))
                    self.assertEqual((marker.x, marker.y, marker.width, marker.height), locked[name])
                else:
                    self.assertIsNone(marker)

        for name in ("combat_16x9_resolve_a.png", "combat_16x9_pending_resolve.png"):
            with self.subTest(name=name, detector="pending"):
                marker = find_pending_marker(frames[name])
                self.assertIsNotNone(marker)
                self.assertGreater(marker.confidence, 0.90)
                self.assertEqual((marker.frame_width, marker.frame_height), (1280, 720))
        for name in ("combat_16x9_locked_a.png", "combat_16x9_locked_b.png",
                     "exploration_hud_16x9.png", "skip_story_screen_16x9.png"):
            with self.subTest(name=name, detector="pending"):
                self.assertIsNone(find_pending_marker(frames[name]))

        for name, frame in frames.items():
            expected_kind, expected_box = prompt_boxes.get(name, (None, None))
            for kind, finder in (("resolve", find_resolve_prompt), ("dodge", find_dodge_prompt)):
                with self.subTest(name=name, kind=kind, size="720p"):
                    found = finder(frame)
                    if kind == expected_kind:
                        self.assertIsNotNone(found)
                        self.assertGreater(found.confidence, 0.70)
                        self.assertEqual((found.x, found.y, found.width, found.height), expected_box)
                    else:
                        self.assertIsNone(found)

    def test_combat_hud_is_present_in_every_native_combat_capture_only(self):
        combat = (
            "combat_16x9_locked_a.png",
            "combat_16x9_locked_b.png",
            "combat_16x9_pending_resolve.png",
            "combat_16x9_resolve_a.png",
            "combat_16x9_dodge_a.png",
            "combat_16x9_dodge_b.png",
        )
        for name in combat:
            with self.subTest(name=name):
                hud = find_combat_hud(_read(name))
                self.assertIsNotNone(hud)
                self.assertGreater(hud.confidence, 0.90)
                self.assertEqual((hud.frame_width, hud.frame_height), (1920, 1080))
                self.assertEqual({anchor for anchor, _ in hud.scores}, {"legend", "status"})
        for name in ("exploration_hud_16x9.png", "skip_story_screen_16x9.png"):
            with self.subTest(name=name):
                self.assertIsNone(find_combat_hud(_read(name)))

    def test_combat_hud_survives_720p_downscale_and_legacy_16x10(self):
        for name in (
            "combat_16x9_locked_a.png",
            "combat_16x9_locked_b.png",
            "combat_16x9_pending_resolve.png",
            "combat_16x9_resolve_a.png",
            "combat_16x9_dodge_a.png",
            "combat_16x9_dodge_b.png",
        ):
            frame = cv2.resize(_read(name), (1280, 720), interpolation=cv2.INTER_AREA)
            with self.subTest(name=name, size="720p"):
                hud = find_combat_hud(frame)
                self.assertIsNotNone(hud)
                self.assertGreater(hud.confidence, 0.70)
                self.assertEqual((hud.frame_width, hud.frame_height), (1280, 720))

        for name in (
            "auto_battle_locked.png",
            "auto_battle_pending.png",
            "auto_battle_pending_dot.png",
            "auto_resolve_prompt.png",
            "auto_dodge_prompt.png",
        ):
            with self.subTest(name=name, size="legacy2304x1440"):
                hud = find_combat_hud(_read(name))
                self.assertIsNotNone(hud)
                self.assertGreater(hud.confidence, 0.90)
                self.assertEqual({anchor for anchor, _ in hud.scores}, {"legend"})
            legacy_small = cv2.resize(_read(name), (1280, 800), interpolation=cv2.INTER_AREA)
            with self.subTest(name=name, size="legacy1280x800"):
                hud = find_combat_hud(legacy_small)
                self.assertIsNotNone(hud)
                self.assertGreater(hud.confidence, 0.75)

        self.assertIsNone(find_combat_hud(None))
        self.assertIsNone(find_combat_hud(np.zeros((1440, 2304, 3), dtype=np.uint8)))
        self.assertIsNone(find_combat_hud(np.zeros((0, 0, 3), dtype=np.uint8)))

    def test_locked_marker_rejects_walk_by_false_positives_from_recorded_video(self):
        # These three frames were recorded while walking, not fighting.  The
        # old bright-pixel-only reticle detector reported F1 scores of roughly
        # 0.72-0.77 on them; the grayscale high-pass confirmation rejects them.
        for name in (
            "combat_16x9_walk_false_positive_a.jpg",
            "combat_16x9_walk_false_positive_b.jpg",
            "combat_16x9_walk_false_positive_c.jpg",
        ):
            with self.subTest(name=name):
                frame = _read(name)
                self.assertEqual(frame.shape[:2], (1080, 1920))
                self.assertIsNone(find_locked_marker(frame))
                self.assertIsNone(find_combat_hud(frame))

    def test_detection_survives_downscaled_sixteen_by_ten_frames(self):
        pending = cv2.resize(_read("auto_battle_pending.png"), (1280, 800), interpolation=cv2.INTER_AREA)
        marker = find_pending_marker(pending)
        self.assertIsNotNone(marker)
        self.assertGreater(marker.confidence, 0.70)
        self.assertEqual((marker.frame_width, marker.frame_height), (1280, 800))
        self.assertIsNone(find_locked_marker(pending))

        locked = cv2.resize(_read("auto_battle_locked.png"), (1280, 800), interpolation=cv2.INTER_AREA)
        lock = find_locked_marker(locked)
        self.assertIsNotNone(lock)
        self.assertGreater(lock.confidence, 0.75)
        self.assertEqual((lock.frame_width, lock.frame_height), (1280, 800))
        self.assertIsNone(find_pending_marker(locked))

    def test_pending_detection_ignores_brightness_offset(self):
        frame = _read("auto_battle_pending.png")
        brighter = cv2.convertScaleAbs(frame, alpha=1.0, beta=20)
        marker = find_pending_marker(brighter)
        self.assertIsNotNone(marker)
        self.assertGreater(marker.confidence, 0.70)

        resized = cv2.resize(_read("auto_battle_pending_dot.png"), (1280, 800), interpolation=cv2.INTER_AREA)
        resized_marker = find_pending_marker(resized)
        self.assertIsNotNone(resized_marker)
        self.assertAlmostEqual(resized_marker.center_x, 1004 / 2304, places=3)
        self.assertAlmostEqual(resized_marker.center_y, 685 / 1440, places=3)

    def test_resolve_and_dodge_icons_are_distinguished_by_shape(self):
        resolve_frame = _read("auto_resolve_prompt.png")
        resolve = find_resolve_prompt(resolve_frame)
        self.assertIsNotNone(resolve)
        self.assertEqual(resolve.kind, "resolve")
        self.assertGreater(resolve.confidence, 0.95)
        self.assertEqual((resolve.x, resolve.y, resolve.width, resolve.height),
                         (1128, 964, 50, 90))
        self.assertIsNone(find_dodge_prompt(resolve_frame))

        dodge_frame = _read("auto_dodge_prompt.png")
        dodge = find_dodge_prompt(dodge_frame)
        self.assertIsNotNone(dodge)
        self.assertEqual(dodge.kind, "dodge")
        self.assertGreater(dodge.confidence, 0.95)
        self.assertEqual((dodge.x, dodge.y, dodge.width, dodge.height),
                         (1104, 966, 100, 86))
        self.assertIsNone(find_resolve_prompt(dodge_frame))

    def test_prompt_icons_ignore_unrelated_screens_and_hud_legend(self):
        for name in ("auto_battle_locked.png", "auto_battle_pending.png",
                     "login_screen.png", "main.png", "resolve_prompt.png",
                     "dodge_prompt.png", "exit_confirm_dialog.png"):
            with self.subTest(name=name):
                frame = _read(name)
                self.assertIsNone(find_resolve_prompt(frame))
                self.assertIsNone(find_dodge_prompt(frame))

    def test_exit_confirm_dialog_never_triggers_prompt_responses(self):
        """The dialog's emblem used to score as both prompts with the wide region."""
        frame = _read("exit_confirm_dialog.png")
        self.assertEqual(frame.shape[:2], (1440, 2304))
        for label, variant in (
                ("native", frame),
                ("downscaled", cv2.resize(frame, (1280, 800), interpolation=cv2.INTER_AREA))):
            with self.subTest(variant=label):
                self.assertIsNone(find_resolve_prompt(variant))
                self.assertIsNone(find_dodge_prompt(variant))

    def test_legacy_wide_region_migrates_to_combat_prompt_band(self):
        config = dict(zip(("Left", "Top", "Right", "Bottom"), LEGACY_PROMPT_REGION))
        self.assertEqual(prompt_region_from_config(config), DEFAULT_PROMPT_REGION)
        self.assertEqual(
            tuple(config[key] for key in ("Left", "Top", "Right", "Bottom")),
            (0.42, 0.62, 0.58, 0.76),
        )
        custom = {"Left": 0.44, "Top": 0.64, "Right": 0.56, "Bottom": 0.74}
        self.assertEqual(prompt_region_from_config(custom), (0.44, 0.64, 0.56, 0.74))
        self.assertEqual(custom["Left"], 0.44)

    def test_prompt_detection_survives_downscale_compression_and_brightness(self):
        for name, finder in (("auto_resolve_prompt.png", find_resolve_prompt),
                             ("auto_dodge_prompt.png", find_dodge_prompt)):
            frame = _read(name)
            with self.subTest(name=name, variant="downscale"):
                small = cv2.resize(frame, (1280, 800), interpolation=cv2.INTER_AREA)
                found = finder(small)
                self.assertIsNotNone(found)
                self.assertGreater(found.confidence, 0.70)
                self.assertEqual((found.frame_width, found.frame_height), (1280, 800))
            with self.subTest(name=name, variant="jpeg"):
                ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                self.assertTrue(ok)
                found = finder(cv2.imdecode(encoded, cv2.IMREAD_COLOR))
                self.assertIsNotNone(found)
                self.assertGreater(found.confidence, 0.85)
            with self.subTest(name=name, variant="darker"):
                found = finder((frame.astype(np.float32) * 0.65).astype(np.uint8))
                self.assertIsNotNone(found)
                self.assertGreater(found.confidence, 0.95)

    def test_prompt_rejects_blank_frames_bad_region_and_unknown_kind(self):
        for frame in (None, np.zeros((0, 0, 3), dtype=np.uint8),
                      np.zeros((720, 1152, 3), dtype=np.uint8)):
            self.assertIsNone(find_resolve_prompt(frame))
            self.assertIsNone(find_dodge_prompt(frame))
        valid = _read("auto_resolve_prompt.png")
        self.assertIsNone(find_resolve_prompt(valid, threshold=0.999999))
        self.assertIsNone(find_resolve_prompt(valid, region=(0.8, 0.25, 0.2, 0.8)))
        self.assertIsNone(find_resolve_prompt(valid, region=(-0.1, 0.25, 0.8, 0.8)))
        with self.assertRaises(ValueError):
            find_prompt(valid, "not_a_prompt")


if __name__ == '__main__':
    unittest.main()
