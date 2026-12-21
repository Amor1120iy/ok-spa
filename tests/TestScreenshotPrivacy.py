"""Offline tests for default-on UID blackout privacy masking."""
from types import SimpleNamespace
import unittest

import numpy as np
from PIL import Image

from src.frame_geometry import (
    CAPTURE_WITH_TITLE_BAR,
    CLIENT_BOTTOM,
    CLIENT_LEFT,
    CLIENT_RIGHT,
    CLIENT_TOP,
)
from src.screenshot_diagnostic import MASK_PRESETS
from src.screenshot_privacy import (
    MASK_ENABLED_KEY,
    install_screenshot_privacy,
    mask_frame,
    privacy_mask_option,
)


def _noise(width=320, height=180):
    return np.random.default_rng(7).integers(0, 256, (height, width, 3), dtype=np.uint8)


def _uid_slices(width, height):
    x1, y1, x2, y2 = MASK_PRESETS['uid']
    return (slice(round(y1 * height), round(y2 * height)),
            slice(round(x1 * width), round(x2 * width)))


class _FakeScreenshot:
    def to_pil_image(self, frame, processor=None):
        return Image.fromarray(frame).copy()


class _FakeNotifications:
    def __init__(self):
        self.received = None

    def _send(self, title, message, images):
        self.received = images
        return True


class _FakeGlobalConfig:
    def __init__(self, values):
        self.values = values

    def get_config(self, option):
        return self.values


class TestPrivacyPolicy(unittest.TestCase):
    def test_option_has_only_the_uid_blackout_switch(self):
        self.assertEqual(privacy_mask_option.default_config, {MASK_ENABLED_KEY: True})
        self.assertEqual(set(privacy_mask_option.config_type), {MASK_ENABLED_KEY})
        self.assertEqual(set(privacy_mask_option.config_description), {MASK_ENABLED_KEY})
        self.assertNotIn('Screenshot Privacy Regions', privacy_mask_option.default_config)
        # The section title is enough: ok-script already renders the per-row
        # config_description, so a section-level description duplicated it.
        self.assertEqual(privacy_mask_option.description, '')
        detail = privacy_mask_option.config_description[MASK_ENABLED_KEY].lower()
        for text in ('uid', 'solid black', 'blank placeholder', '16:9', 'template captures'):
            self.assertIn(text, detail)
        for text in ('mosaic',):
            self.assertNotIn(text, detail)
        self.assertIn('Game recognition still uses the original image.', privacy_mask_option.config_description[MASK_ENABLED_KEY])
        self.assertIn('Template captures, logs, and reports are not masked', privacy_mask_option.config_description[MASK_ENABLED_KEY])

    def test_default_mask_blacks_out_only_the_bottom_left_uid_box(self):
        frame = _noise()
        original = frame.copy()
        masked = mask_frame(frame)
        self.assertIsNot(masked, frame)
        self.assertTrue(np.array_equal(frame, original), 'masking mutated the input')
        height, width = frame.shape[:2]
        rows, cols = _uid_slices(width, height)
        self.assertLess(cols.stop, width // 2, 'UID box must be on the left')
        self.assertGreater(rows.start, height // 2, 'UID box must be near the bottom')
        self.assertTrue(np.all(masked[rows, cols] == 0), 'UID box must be solid black')

        expected = original.copy()
        expected[rows, cols] = 0
        self.assertTrue(np.array_equal(masked, expected), 'pixels outside the UID box changed')
        for removed in ('topbar', 'chat', 'minimap'):
            self.assertNotIn(removed, MASK_PRESETS)

    def test_disable_and_legacy_region_values(self):
        frame = _noise()
        disabled = {MASK_ENABLED_KEY: False, 'Screenshot Privacy Regions': ['Chat panel']}
        self.assertIs(mask_frame(frame, disabled), frame)
        for corrupt in (None, 0, 'false', []):
            with self.subTest(corrupt=corrupt):
                self.assertTrue(np.array_equal(mask_frame(frame, {MASK_ENABLED_KEY: corrupt}), mask_frame(frame)))

        # An old saved region list must not re-enable extra masks or disable the UID mask.
        legacy = {MASK_ENABLED_KEY: True, 'Screenshot Privacy Regions': ['Chat panel']}
        self.assertTrue(np.array_equal(mask_frame(frame, legacy), mask_frame(frame)))
        self.assertTrue(np.array_equal(mask_frame(frame, {}), mask_frame(frame)))

    def test_pil_and_numpy_types_are_preserved(self):
        rgb = _noise()
        image = Image.fromarray(rgb)
        masked_image = mask_frame(image)
        self.assertIsInstance(masked_image, Image.Image)
        self.assertEqual(masked_image.mode, 'RGB')
        self.assertTrue(np.array_equal(np.asarray(image), rgb), 'PIL input was mutated')
        self.assertTrue(np.array_equal(mask_frame(rgb), mask_frame(image)))
        rows, cols = _uid_slices(rgb.shape[1], rgb.shape[0])
        self.assertTrue(np.all(np.asarray(masked_image)[rows, cols] == 0))

        rgba = Image.fromarray(np.dstack((rgb, np.full(rgb.shape[:2], 128, np.uint8))), 'RGBA')
        masked_rgba = np.asarray(mask_frame(rgba))
        self.assertEqual(masked_rgba.shape[2], 4)
        self.assertTrue(np.all(masked_rgba[rows, cols, :3] == 0))
        self.assertTrue(np.all(masked_rgba[rows, cols, 3] == 255), 'blackout must stay opaque in RGBA images')

        gray = Image.fromarray(np.full((90, 160), 200, np.uint8), 'L')
        masked_gray = mask_frame(gray)
        self.assertEqual(masked_gray.mode, 'RGB')
        rows, cols = _uid_slices(160, 90)
        self.assertTrue(np.all(np.asarray(masked_gray)[rows, cols] == 0))


class TestPrivacyLayoutFallback(unittest.TestCase):
    def _barred(self, top=0, bottom=0, left=0, right=0, width=320, height=180):
        frame = _noise(width, height)
        if top:
            frame[:top] = 0
        if bottom:
            frame[-bottom:] = 0
        if left:
            frame[:, :left] = 0
        if right:
            frame[:, -right:] = 0
        return frame

    def test_dark_edge_bands_replace_the_masked_copy_with_a_placeholder(self):
        for bands in ({'top': 12}, {'bottom': 12}, {'left': 12}, {'right': 12}):
            with self.subTest(bands=bands):
                frame = self._barred(**bands)
                original = frame.copy()
                masked = mask_frame(frame)
                self.assertEqual(masked.shape, frame.shape)
                self.assertEqual(masked.dtype, np.uint8)
                self.assertTrue(np.all(masked == 24), 'barred frame must not keep any pixels')
                self.assertTrue(np.array_equal(frame, original), 'masking mutated the input')

    def test_non_16_9_and_invalid_frames_use_a_placeholder(self):
        frames = {
            'wider': _noise(300, 160),
            'taller': _noise(300, 200),
            'small non-16:9': _noise(16, 10),
            'all black': np.zeros((180, 320, 3), np.uint8),
            'one channel': np.full((180, 320, 1), 200, np.uint8),
            '2d': np.full((100, 160), 200, np.uint8),
        }
        for name, frame in frames.items():
            with self.subTest(name=name):
                original = frame.copy()
                masked = mask_frame(frame)
                self.assertEqual(masked.shape, frame.shape)
                self.assertEqual(masked.dtype, frame.dtype)
                self.assertTrue(np.all(masked == 24), 'unverified layout must be fully blank')
                self.assertTrue(np.array_equal(frame, original))

    def test_pil_placeholder_keeps_mode_and_becomes_opaque(self):
        rgb = _noise(300, 160)
        self.assertEqual(mask_frame(Image.fromarray(rgb)).mode, 'RGB')
        self.assertTrue(np.all(np.asarray(mask_frame(Image.fromarray(rgb))) == 24))

        rgba = Image.fromarray(np.dstack((rgb, np.full(rgb.shape[:2], 0, np.uint8))), 'RGBA')
        masked_rgba = mask_frame(rgba)
        self.assertEqual(masked_rgba.mode, 'RGBA')
        array = np.asarray(masked_rgba)
        self.assertTrue(np.all(array[..., :3] == 24))
        self.assertTrue(np.all(array[..., 3] == 255), 'placeholder must be opaque')

        gray = Image.fromarray(np.full((200, 300), 200, np.uint8), 'L')
        masked_gray = mask_frame(gray)
        self.assertEqual(masked_gray.mode, 'RGB')
        self.assertTrue(np.all(np.asarray(masked_gray) == 24))

    def test_known_title_bar_capture_is_masked_by_client_area(self):
        height, width = CAPTURE_WITH_TITLE_BAR
        frame = np.zeros((height, width, 3), np.uint8)
        client = _noise(
            CLIENT_RIGHT - CLIENT_LEFT,
            CLIENT_BOTTOM - CLIENT_TOP,
        )
        frame[CLIENT_TOP:CLIENT_BOTTOM, CLIENT_LEFT:CLIENT_RIGHT] = client
        original = frame.copy()
        masked = mask_frame(frame)
        self.assertTrue(np.array_equal(frame, original))
        self.assertFalse(np.array_equal(masked, frame))

        client_height = CLIENT_BOTTOM - CLIENT_TOP
        client_width = CLIENT_RIGHT - CLIENT_LEFT
        rows, cols = _uid_slices(client_width, client_height)
        client_rows = slice(CLIENT_TOP + rows.start, CLIENT_TOP + rows.stop)
        client_cols = slice(CLIENT_LEFT + cols.start, CLIENT_LEFT + cols.stop)
        self.assertTrue(np.all(masked[client_rows, client_cols] == 0))
        expected = original.copy()
        expected[client_rows, client_cols] = 0
        self.assertTrue(np.array_equal(masked, expected))

        # A dark band inside the client area means the ratio is no longer trusted.
        barred = frame.copy()
        barred[CLIENT_BOTTOM - 20:CLIENT_BOTTOM, CLIENT_LEFT:CLIENT_RIGHT] = 0
        self.assertTrue(np.all(mask_frame(barred) == 24))

    def test_disabled_switch_returns_the_original_even_for_unverified_frames(self):
        frame = self._barred(top=12)
        disabled = {MASK_ENABLED_KEY: False}
        self.assertIs(mask_frame(frame, disabled), frame)
        image = Image.fromarray(frame)
        self.assertIs(mask_frame(image, disabled), image)


class TestPrivacyInstall(unittest.TestCase):
    def test_screenshot_and_notification_wrappers_follow_live_setting(self):
        config = {MASK_ENABLED_KEY: True}
        app = SimpleNamespace(global_config=_FakeGlobalConfig(config))
        screenshot = _FakeScreenshot()
        notifications = _FakeNotifications()

        install_screenshot_privacy(app, screenshot_cls=_FakeScreenshot, notification_cls=_FakeNotifications)
        wrapped_shot = _FakeScreenshot.to_pil_image
        wrapped_send = _FakeNotifications._send
        install_screenshot_privacy(app, screenshot_cls=_FakeScreenshot, notification_cls=_FakeNotifications)
        self.assertIs(_FakeScreenshot.to_pil_image, wrapped_shot)
        self.assertIs(_FakeNotifications._send, wrapped_send)

        frame = _noise()
        raw_copy = frame.copy()
        expected = mask_frame(frame, config)

        image = screenshot.to_pil_image(frame)
        self.assertIsInstance(image, Image.Image)
        self.assertTrue(np.array_equal(np.asarray(image), expected))
        self.assertTrue(np.array_equal(frame, raw_copy), 'saving a screenshot mutated the live frame')

        sent = [frame.copy()]
        notifications._send('title', 'message', sent)
        self.assertEqual(len(notifications.received), 1)
        self.assertTrue(np.array_equal(notifications.received[0], expected))
        self.assertTrue(np.array_equal(sent[0], frame), 'notification masking mutated its input')

        # Turning the setting off takes effect on the next save without restarting.
        config[MASK_ENABLED_KEY] = False
        self.assertTrue(np.array_equal(np.asarray(screenshot.to_pil_image(frame)), frame))
        notifications._send('title', 'message', [frame.copy()])
        self.assertTrue(np.array_equal(notifications.received[0], frame))


if __name__ == '__main__':
    unittest.main()
