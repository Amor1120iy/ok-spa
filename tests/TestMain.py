import os
import time
import unittest
from unittest.mock import Mock, PropertyMock, patch

from ok import TriggerTask
from ok.test.TaskTestCase import TaskTestCase

from src.config import config
from src.tasks.AutoDodgeTask import AutoDodgeTask
from src.tasks.AutoResolveTask import AutoResolveTask
from src.tasks.ScreenReadTask import ScreenReadTask

IMAGE_DIR = os.path.join(os.path.dirname(__file__), 'images')
IMAGE = os.path.join(IMAGE_DIR, 'main.png')
RESOLVE_IMAGE = os.path.join(IMAGE_DIR, 'resolve_prompt.png')
DODGE_IMAGE = os.path.join(IMAGE_DIR, 'dodge_prompt.png')
# TaskTestCase.setUpClass clears config['trigger_tasks'] before init_ok; capture the
# shipped registration while the module is imported.
REGISTERED_TRIGGER_TASKS = list(config.get('trigger_tasks', []))


class TestIcons(unittest.TestCase):
    def test_windows_icon_matches_png(self):
        from PIL import Image
        from src.app_icon import ROOT

        with Image.open(ROOT / 'icons/icon.png') as png, Image.open(ROOT / 'icons/icon.ico') as ico:
            self.assertEqual(png.size, (512, 512))
            self.assertEqual(ico.ico.sizes(), {(s, s) for s in (16, 24, 32, 48, 64, 128, 256)})
            for size in ico.ico.sizes():
                with self.subTest(size=size):
                    expected = png.convert('RGBA').resize(size, Image.Resampling.LANCZOS)
                    self.assertTrue(expected.tobytes() == ico.ico.getimage(size).convert('RGBA').tobytes(),
                                    'Regenerate both icons with tools/make_icon.py')


class TestOkSpaTasks(TaskTestCase):
    """All OCR-based tests share one ok instance (init_ok cannot be repeated per class)."""

    task_class = ScreenReadTask
    config = config
    auto_task = None
    dodge_task = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from ok import og
        from ok.test import ok
        cls.auto_task = AutoResolveTask(og.executor, None)
        cls.auto_task.feature_set = ok.feature_set
        cls.auto_task.after_init(executor=ok.task_executor, scene=ok.task_executor.scene)
        cls.dodge_task = AutoDodgeTask(og.executor, None)
        cls.dodge_task.feature_set = ok.feature_set
        cls.dodge_task.after_init(executor=ok.task_executor, scene=ok.task_executor.scene)

    def setUp(self):
        self.task.config.reset_to_default()
        self.auto_task.config.reset_to_default()
        self.auto_task._last_click_at = 0.0
        self.dodge_task.config.reset_to_default()
        self.dodge_task._last_press_at = 0.0

    # ---- ScreenReadTask ----

    def test_default_config(self):
        self.assertEqual(self.task.config.get("Left"), 0.0)
        self.assertEqual(self.task.config.get("Top"), 0.0)
        self.assertEqual(self.task.config.get("Right"), 1.0)
        self.assertEqual(self.task.config.get("Bottom"), 1.0)
        self.assertTrue(self.task.config.get("Save Screenshot"))
        # 实机验证：窗口消息点击无效，只配置前台真实输入。
        self.assertEqual(config['windows']['interaction'][0], 'Pynput')
        self.assertNotIn('PostMessage', config['windows']['interaction'])
        self.assertEqual(config['windows']['capture_method'][0], 'WGC')
        self.assertNotIn('child_session', config)

    def test_validate_region_accepts_valid_values(self):
        for key, value in (("Left", 0.1), ("Right", 0.9), ("Top", 0.1), ("Bottom", 0.9)):
            self.assertIsNone(self.task.validate_config(key, value), key)

    def test_validate_region_rejects_out_of_range(self):
        self.assertIsNotNone(self.task.validate_config("Left", -0.01))
        self.assertIsNotNone(self.task.validate_config("Left", 1.01))
        self.assertIsNotNone(self.task.validate_config("Top", -1))
        self.assertIsNotNone(self.task.validate_config("Bottom", 2))
        self.assertIsNotNone(self.task.validate_config("Left", "0.5"))

    def test_validate_region_rejects_inverted_or_empty_region(self):
        self.assertIsNotNone(self.task.validate_config("Left", 1.0))  # Left == Right，空区域
        self.assertIsNotNone(self.task.validate_config("Right", 0.0))  # Right == Left
        self.assertIsNotNone(self.task.validate_config("Top", 1.0))
        self.assertIsNotNone(self.task.validate_config("Bottom", 0.0))

    def test_run_recognizes_text_from_image(self):
        self.set_image(IMAGE)
        self.task.config["Left"] = 0.5
        self.task.config["Top"] = 0.5
        self.task.config["Right"] = 1.0
        self.task.config["Bottom"] = 1.0
        self.task.config["Save Screenshot"] = False
        self.task.run()
        count = self.task.info_get("Recognized Count")
        texts = self.task.info_get("Recognized Text")
        self.assertIsInstance(count, int)
        self.assertGreater(count, 0)
        self.assertIsInstance(texts, list)
        self.assertEqual(count, len(texts))
        joined = "".join(texts)
        self.assertIn("商城", joined)

    # ---- AutoResolveTask (trigger task) ----

    def test_auto_resolve_is_enabled_trigger_and_registered(self):
        self.assertIsInstance(self.auto_task, TriggerTask)
        self.assertGreater(self.auto_task.trigger_interval, 0)
        self.assertTrue(self.auto_task.config.get("_enabled"))
        self.assertIn(['src.tasks.AutoResolveTask', 'AutoResolveTask'], REGISTERED_TRIGGER_TASKS)

    def test_auto_resolve_defaults(self):
        self.assertEqual(self.auto_task.config.get("Prompt Text"), ["化解", "Resolve"])
        self.assertEqual(self.auto_task.config.get("Left"), 0.2)
        self.assertEqual(self.auto_task.config.get("Top"), 0.25)
        self.assertEqual(self.auto_task.config.get("Right"), 0.8)
        self.assertEqual(self.auto_task.config.get("Bottom"), 0.8)
        self.assertEqual(self.auto_task.config.get("OCR Threshold"), 0.5)
        self.assertEqual(self.auto_task.config.get("Click Cooldown (s)"), 0.8)

    def test_auto_resolve_validate_region(self):
        for key, value in (("Left", 0.1), ("Right", 0.9), ("Top", 0.1), ("Bottom", 0.9)):
            self.assertIsNone(self.auto_task.validate_config(key, value), key)
        for key, value in (("Left", -0.01), ("Left", 1.01), ("Top", -1), ("Bottom", 2),
                           ("Left", "0.5"), ("Left", True)):
            self.assertIsNotNone(self.auto_task.validate_config(key, value), (key, value))
        self.assertIsNotNone(self.auto_task.validate_config("Left", 0.8))   # Left == Right
        self.assertIsNotNone(self.auto_task.validate_config("Right", 0.2))
        self.assertIsNotNone(self.auto_task.validate_config("Top", 0.8))
        self.assertIsNotNone(self.auto_task.validate_config("Bottom", 0.25))

    def test_auto_resolve_validate_prompt_threshold_and_cooldown(self):
        self.assertIsNone(self.auto_task.validate_config("Prompt Text", ["化解"]))
        self.assertIsNotNone(self.auto_task.validate_config("Prompt Text", []))
        self.assertIsNotNone(self.auto_task.validate_config("Prompt Text", "化解"))
        self.assertIsNotNone(self.auto_task.validate_config("Prompt Text", [""]))
        self.assertIsNone(self.auto_task.validate_config("OCR Threshold", 0.3))
        self.assertIsNotNone(self.auto_task.validate_config("OCR Threshold", -0.1))
        self.assertIsNotNone(self.auto_task.validate_config("OCR Threshold", 1.1))
        self.assertIsNone(self.auto_task.validate_config("Click Cooldown (s)", 0))
        self.assertIsNotNone(self.auto_task.validate_config("Click Cooldown (s)", -1))
        self.assertIsNotNone(self.auto_task.validate_config("Click Cooldown (s)", 11))
        self.assertIsNotNone(self.auto_task.validate_config("Click Cooldown (s)", True))

    def test_auto_resolve_right_clicks_on_prompt(self):
        self.set_image(RESOLVE_IMAGE)
        with patch.object(self.auto_task, "_is_foreground", return_value=True), \
                patch.object(self.auto_task, "right_click") as right_click:
            result = self.auto_task.run()
        self.assertTrue(result)
        right_click.assert_called_once()
        x, y = right_click.call_args.args[:2]
        self.assertGreater(x, 0)
        self.assertLess(x, 1094)
        self.assertGreater(y, 0)
        self.assertLess(y, 866)
        self.assertEqual(self.auto_task.info_get("Last Prompt"), "化解")

    def test_auto_resolve_does_nothing_on_plain_frame(self):
        self.set_image(IMAGE)
        with patch.object(self.auto_task, "_is_foreground", return_value=True), \
                patch.object(self.auto_task, "right_click") as right_click:
            result = self.auto_task.run()
        self.assertFalse(result)
        right_click.assert_not_called()

    def test_auto_resolve_does_nothing_when_game_is_not_foreground(self):
        self.set_image(RESOLVE_IMAGE)
        with patch.object(self.auto_task, "_is_foreground", return_value=False), \
                patch.object(self.auto_task, "right_click") as right_click:
            result = self.auto_task.run()
        self.assertFalse(result)
        right_click.assert_not_called()

    def test_auto_resolve_cooldown_prevents_double_click(self):
        self.set_image(RESOLVE_IMAGE)
        self.auto_task._last_click_at = time.monotonic()
        with patch.object(self.auto_task, "_is_foreground", return_value=True), \
                patch.object(self.auto_task, "right_click") as right_click:
            result = self.auto_task.run()
        self.assertFalse(result)
        right_click.assert_not_called()

    def test_combat_discards_prompt_on_focus_loss(self):
        for task, action, clock in ((self.auto_task, 'right_click', '_last_click_at'),
                                    (self.dodge_task, 'send_key', '_last_press_at')):
            with self.subTest(action=action), patch.object(task, clock, 0), \
                    patch.object(task, '_is_foreground', side_effect=[True, False]), \
                    patch.object(task, 'ocr', return_value=[Mock(confidence=0.95)]) as ocr, \
                    patch.object(task, action) as send:
                self.assertFalse(task.run())
                ocr.assert_called_once()
                send.assert_not_called()
                self.assertEqual(getattr(task, clock), 0)

    def test_auto_resolve_is_foreground_uses_hwnd_window(self):
        hwnd_window = Mock()
        hwnd_window.is_foreground.return_value = True
        with patch.object(self.auto_task.executor, 'paused', False), \
                patch.object(AutoResolveTask, "hwnd", new_callable=PropertyMock, return_value=hwnd_window):
            self.assertTrue(self.auto_task._is_foreground())
        hwnd_window.is_foreground.assert_called_once_with()

        hwnd_window.is_foreground.return_value = False
        with patch.object(AutoResolveTask, "hwnd", new_callable=PropertyMock, return_value=hwnd_window):
            self.assertFalse(self.auto_task._is_foreground())

        with patch.object(AutoResolveTask, "hwnd", new_callable=PropertyMock, return_value=None):
            self.assertFalse(self.auto_task._is_foreground())

        hwnd_window.is_foreground.side_effect = RuntimeError("window was destroyed")
        with patch.object(AutoResolveTask, "hwnd", new_callable=PropertyMock, return_value=hwnd_window):
            self.assertFalse(self.auto_task._is_foreground())

    # ---- AutoDodgeTask (trigger task, grouped under Combat Assist) ----

    def test_combat_tasks_use_trigger_branch_instead_of_top_level_tab(self):
        for task in (self.auto_task, self.dodge_task):
            self.assertEqual(task.trigger_branch, "Combat Assist")
            self.assertIsNone(task.group_name)

    def test_combat_branch_reuses_rows_and_preserves_independent_switches(self):
        from PySide6.QtCore import QCoreApplication, QEvent
        from ok.ui.qt.tasks.tasks_page import KIND_TRIGGER, TasksPage, communicate
        from src.globals import Globals
        from types import SimpleNamespace

        with patch.object(TasksPage, 'collect_tasks', return_value=(
            [self.task], [self.auto_task, self.dodge_task]
        )):
            page = TasksPage()
            self.addCleanup(page.deleteLater)
            self.addCleanup(page.dispose)
            window = SimpleNamespace(tasks_page=page)
            with patch('src.app_icon.apply_icon'):
                Globals(None).on_show_main_window(window)
            branches = window.trigger_branches
            page.set_filter(KIND_TRIGGER)
            self.assertNotIn('group:Combat Assist', page.filter_tabs.keys())
            branch = branches.branches['Combat Assist']
            self.assertEqual(branch.rows.count(), 2)
            for task in (self.auto_task, self.dodge_task):
                self.assertIs(page.rows[task].parentWidget(), branch.body)
                self.assertEqual(page.trigger_section.rows_layout.indexOf(page.rows[task]), -1)
            with patch('ok.ui.qt.tasks.tasks_page.set_trigger_enabled') as toggle:
                dodge_switch = page.rows[self.dodge_task].switch
                dodge_state = dodge_switch.isChecked()
                resolve_switch = page.rows[self.auto_task].switch
                resolve_switch.click()
                toggle.assert_called_once_with(self.auto_task, resolve_switch.isChecked())
                self.assertEqual(dodge_switch.isChecked(), dodge_state)
                toggle.reset_mock()
                resolve_state = resolve_switch.isChecked()
                dodge_switch.click()
                toggle.assert_called_once_with(self.dodge_task, dodge_switch.isChecked())
                self.assertEqual(resolve_switch.isChecked(), resolve_state)
                toggle.reset_mock()
                branch.header.click()
                self.assertTrue(branch.body.isHidden())
                page.select_task(self.dodge_task)
                toggle.assert_not_called()
            communicate.task_list_updated.emit()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            self.assertIs(branches.branches['Combat Assist'], branch)
            self.assertEqual(branch.rows.count(), 2)
            self.assertTrue(branch.body.isHidden())

    def test_auto_dodge_is_enabled_trigger_and_registered(self):
        self.assertIsInstance(self.dodge_task, TriggerTask)
        self.assertGreater(self.dodge_task.trigger_interval, 0)
        self.assertTrue(self.dodge_task.config.get("_enabled"))
        self.assertIn(['src.tasks.AutoDodgeTask', 'AutoDodgeTask'], REGISTERED_TRIGGER_TASKS)

    def test_auto_dodge_defaults(self):
        self.assertEqual(self.dodge_task.name, "Auto Dodge")
        self.assertEqual(self.dodge_task.config.get("Prompt Text"), ["闪避", "Dodge"])
        self.assertEqual(self.dodge_task.config.get("Dodge Key"), "shift")
        self.assertEqual(self.dodge_task.config.get("Key Hold (s)"), 0.05)
        self.assertEqual(self.dodge_task.config.get("Left"), 0.2)
        self.assertEqual(self.dodge_task.config.get("Top"), 0.25)
        self.assertEqual(self.dodge_task.config.get("Right"), 0.8)
        self.assertEqual(self.dodge_task.config.get("Bottom"), 0.8)
        self.assertEqual(self.dodge_task.config.get("OCR Threshold"), 0.5)
        self.assertEqual(self.dodge_task.config.get("Press Cooldown (s)"), 0.8)

    def test_auto_dodge_validate_config(self):
        for key, value in (("Left", 0.1), ("Right", 0.9), ("Top", 0.1), ("Bottom", 0.9),
                           ("Prompt Text", ["闪避"]), ("OCR Threshold", 0.3),
                           ("Press Cooldown (s)", 0), ("Key Hold (s)", 0.1),
                           ("Dodge Key", "shift"), ("Dodge Key", "Space"), ("Dodge Key", "e")):
            self.assertIsNone(self.dodge_task.validate_config(key, value), (key, value))
        for key, value in (("Left", -0.01), ("Left", 1.01), ("Left", 0.8), ("Right", 0.2),
                           ("Top", 0.8), ("Bottom", 0.25), ("Left", "0.5"), ("Left", True),
                           ("Prompt Text", []), ("Prompt Text", "闪避"), ("Prompt Text", [""]),
                           ("OCR Threshold", -0.1), ("OCR Threshold", 1.1),
                           ("Press Cooldown (s)", -1), ("Press Cooldown (s)", 11),
                           ("Press Cooldown (s)", True), ("Key Hold (s)", -0.1),
                           ("Key Hold (s)", 1.1), ("Key Hold (s)", False),
                           ("Dodge Key", ""), ("Dodge Key", "not_a_key"), ("Dodge Key", 1)):
            self.assertIsNotNone(self.dodge_task.validate_config(key, value), (key, value))

    def test_auto_dodge_presses_key_on_prompt(self):
        self.set_image(DODGE_IMAGE)
        with patch.object(self.dodge_task, "_is_foreground", return_value=True), \
                patch.object(self.dodge_task, "send_key") as send_key:
            result = self.dodge_task.run()
        self.assertTrue(result)
        send_key.assert_called_once()
        self.assertEqual(send_key.call_args.args[0], "shift")
        self.assertEqual(send_key.call_args.kwargs.get("down_time"), 0.05)
        self.assertEqual(self.dodge_task.info_get("Last Prompt"), "闪避")

    def test_auto_dodge_does_nothing_on_plain_frame(self):
        self.set_image(IMAGE)
        with patch.object(self.dodge_task, "_is_foreground", return_value=True), \
                patch.object(self.dodge_task, "send_key") as send_key:
            result = self.dodge_task.run()
        self.assertFalse(result)
        send_key.assert_not_called()

    def test_auto_dodge_does_nothing_when_game_is_not_foreground(self):
        self.set_image(DODGE_IMAGE)
        with patch.object(self.dodge_task, "_is_foreground", return_value=False), \
                patch.object(self.dodge_task, "send_key") as send_key:
            result = self.dodge_task.run()
        self.assertFalse(result)
        send_key.assert_not_called()

    def test_auto_dodge_cooldown_prevents_double_press(self):
        self.set_image(DODGE_IMAGE)
        self.dodge_task._last_press_at = time.monotonic()
        with patch.object(self.dodge_task, "_is_foreground", return_value=True), \
                patch.object(self.dodge_task, "send_key") as send_key:
            result = self.dodge_task.run()
        self.assertFalse(result)
        send_key.assert_not_called()

    def test_auto_dodge_is_foreground_uses_hwnd(self):
        hwnd_window = Mock()
        hwnd_window.is_foreground.return_value = True
        with patch.object(self.dodge_task.executor, 'paused', False), \
                patch.object(AutoDodgeTask, "hwnd", new_callable=PropertyMock, return_value=hwnd_window):
            self.assertTrue(self.dodge_task._is_foreground())
        hwnd_window.is_foreground.assert_called_once_with()

        hwnd_window.is_foreground.return_value = False
        with patch.object(AutoDodgeTask, "hwnd", new_callable=PropertyMock, return_value=hwnd_window):
            self.assertFalse(self.dodge_task._is_foreground())

        with patch.object(AutoDodgeTask, "hwnd", new_callable=PropertyMock, return_value=None):
            self.assertFalse(self.dodge_task._is_foreground())

        hwnd_window.is_foreground.side_effect = RuntimeError("window was destroyed")
        with patch.object(AutoDodgeTask, "hwnd", new_callable=PropertyMock, return_value=hwnd_window):
            self.assertFalse(self.dodge_task._is_foreground())


if __name__ == '__main__':
    unittest.main()
