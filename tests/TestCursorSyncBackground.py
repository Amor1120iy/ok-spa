"""Offline tests for the cursor-synchronised background interaction backend.

The real cursor, keyboard state and window handles are replaced with fakes so
these tests never move the desktop pointer or send input to a real game.
"""
import unittest
from unittest.mock import patch

import win32con

import src.compat.ok_script.cursor_sync as cursor_sync
from src.compat.ok_script.cursor_sync import CursorSyncBackground, WM_ACTIVATEAPP
from src.input_guard import is_background_interaction, is_foreground_interaction

SCREEN_OFFSET = (1000, 500)
GAME_HWND = 0x200
OTHER_HWND = 0x999


class FakeCapture:
    width = 1920
    height = 1080


class FakeWindow:
    def __init__(self):
        self.visible_monitors = []
        self.hwnd = GAME_HWND
        self.top_hwnd = 0
        self.hwnds = []

    def get_top_window_cords(self, x, y):
        return int(x), int(y)

    def is_foreground(self):
        return False


class CursorSyncTestBase(unittest.TestCase):
    def setUp(self):
        self.window = FakeWindow()
        self.interaction = CursorSyncBackground(FakeCapture(), self.window)
        self.messages = []
        self.posted_messages = []
        self.sync_messages = []
        self.cursor = [(10, 10)]
        self.cursor_set_calls = []
        self.user_busy = False
        self.foreground_hwnd = OTHER_HWND
        self.on_sleep = None
        self.raise_after_down = False
        self.raise_after_real_down = False
        self.point_hits = True
        self.real_buttons = []
        self.wheels = []
        patches = [
            patch.object(cursor_sync.win32gui, "GetForegroundWindow",
                         side_effect=lambda: self.foreground_hwnd),
            patch.object(cursor_sync.win32gui, "IsWindow", return_value=True),
            patch.object(cursor_sync.win32gui, "ClientToScreen",
                         side_effect=lambda hwnd, pt: (pt[0] + SCREEN_OFFSET[0], pt[1] + SCREEN_OFFSET[1])),
            patch.object(cursor_sync.win32gui, "ScreenToClient",
                         side_effect=lambda hwnd, pt: (pt[0] - SCREEN_OFFSET[0], pt[1] - SCREEN_OFFSET[1])),
            patch.object(cursor_sync.win32gui, "PostMessage", side_effect=self._post),
            patch.object(cursor_sync.win32gui, "SendMessageTimeout",
                         side_effect=self._send_timeout),
            patch.object(cursor_sync.win32process, "GetWindowThreadProcessId", return_value=(1, 77)),
            patch.object(cursor_sync, "_cursor_pos", side_effect=lambda: self.cursor[0]),
            patch.object(cursor_sync, "_set_cursor_pos", side_effect=self._set_cursor),
            patch.object(cursor_sync, "_user_input_held", side_effect=lambda: self.user_busy),
            patch.object(cursor_sync, "_real_button", side_effect=self._real_button),
            patch.object(cursor_sync, "_real_wheel", side_effect=lambda amount: self.wheels.append(amount)),
            patch.object(cursor_sync, "_point_hits_window", side_effect=lambda root, x, y: self.point_hits),
            patch.object(cursor_sync.time, "sleep", side_effect=self._sleep),
        ]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def _post(self, hwnd, message, wparam, lparam):
        entry = (int(hwnd), int(message), int(wparam), int(lparam))
        self.posted_messages.append(entry)
        self.messages.append(entry)

    def _send_timeout(self, hwnd, message, wparam, lparam, flags, timeout):
        entry = (int(hwnd), int(message), int(wparam), int(lparam))
        self.sync_messages.append(entry + (int(flags), int(timeout)))
        self.messages.append(entry)
        return 0

    def _set_cursor(self, point):
        point = (int(point[0]), int(point[1]))
        self.cursor_set_calls.append(point)
        self.cursor[0] = point

    def _real_button(self, down, key):
        self.real_buttons.append((bool(down), key))

    def _sleep(self, seconds):
        if self.raise_after_down and any(m[1] == win32con.WM_LBUTTONDOWN for m in self.messages):
            raise RuntimeError("simulated failure while the button is down")
        if self.raise_after_real_down and any(down for down, _key in self.real_buttons):
            raise RuntimeError("simulated failure while the real button is down")
        if self.on_sleep is not None:
            self.on_sleep(seconds)

    def messages_of(self, *kinds):
        return [m for m in self.messages if m[1] in kinds]

    def lparam_xy(self, lparam):
        return lparam & 0xFFFF, (lparam >> 16) & 0xFFFF


class TestCursorSyncClick(CursorSyncTestBase):
    def test_click_moves_cursor_posts_messages_then_restores_cursor(self):
        self.assertTrue(self.interaction.click(150, 260, down_time=0.02))
        kinds = [m[1] for m in self.messages_of(
            WM_ACTIVATEAPP, win32con.WM_MOUSEMOVE,
            win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP)]
        self.assertEqual(kinds, [
            WM_ACTIVATEAPP, win32con.WM_MOUSEMOVE,
            win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP, WM_ACTIVATEAPP,
        ])
        app_on = self.messages_of(WM_ACTIVATEAPP)[0]
        app_off = self.messages_of(WM_ACTIVATEAPP)[1]
        self.assertEqual((app_on[0], app_on[2], app_on[3]), (GAME_HWND, 1, 77))
        self.assertEqual((app_off[0], app_off[2]), (GAME_HWND, 0))
        # 光标先到目标屏幕点（客户区 + 偏移），点击后回到原位置。
        self.assertEqual(self.cursor_set_calls,
                         [(1000 + 150, 500 + 260), (10, 10)])
        self.assertEqual(self.cursor, [(10, 10)])
        move = self.messages_of(win32con.WM_MOUSEMOVE)[0]
        self.assertEqual(self.lparam_xy(move[3]), (150, 260))
        down = self.messages_of(win32con.WM_LBUTTONDOWN)[0]
        up = self.messages_of(win32con.WM_LBUTTONUP)[0]
        self.assertEqual(down[2], win32con.MK_LBUTTON)
        self.assertEqual(self.lparam_xy(down[3]), (150, 260))
        self.assertEqual(up[2], 0)
        self.assertEqual(self.lparam_xy(up[3]), (150, 260))

    def test_right_button_messages(self):
        self.assertTrue(self.interaction.click(40, 50, key="right"))
        down = self.messages_of(win32con.WM_RBUTTONDOWN)
        up = self.messages_of(win32con.WM_RBUTTONUP)
        self.assertEqual(len(down), 1)
        self.assertEqual(down[0][2], win32con.MK_RBUTTON)
        self.assertEqual(len(up), 1)
        self.assertEqual(self.messages_of(win32con.WM_LBUTTONDOWN), [])

    def test_foreground_game_uses_real_mouse_instead_of_posted_buttons(self):
        self.foreground_hwnd = GAME_HWND
        self.assertTrue(self.interaction.click(150, 260))
        self.assertEqual(self.messages_of(WM_ACTIVATEAPP), [])
        # 游戏在前台时投递的按键消息会被客户端忽略：必须走真实鼠标。
        self.assertEqual(self.messages_of(win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP), [])
        self.assertEqual(self.real_buttons, [(True, "left"), (False, "left")])
        self.assertEqual(self.cursor_set_calls, [(1000 + 150, 500 + 260), (10, 10)])
        self.assertIs(self.interaction.last_click_succeeded, True)

    def test_foreground_right_click_uses_real_right_button(self):
        self.foreground_hwnd = GAME_HWND
        self.assertTrue(self.interaction.click(40, 50, key="right"))
        self.assertEqual(self.real_buttons, [(True, "right"), (False, "right")])
        self.assertEqual(self.messages_of(
            win32con.WM_RBUTTONDOWN, win32con.WM_RBUTTONUP), [])

    def test_foreground_click_is_skipped_when_target_is_covered(self):
        self.foreground_hwnd = GAME_HWND
        self.point_hits = False
        self.assertFalse(self.interaction.click(150, 260))
        self.assertEqual(self.real_buttons, [])
        self.assertEqual(self.cursor, [(10, 10)])
        self.assertIs(self.interaction.last_click_succeeded, False)

    def test_foreground_click_aborts_if_game_loses_foreground_during_settle(self):
        self.foreground_hwnd = GAME_HWND

        def user_switches_away(_seconds):
            self.foreground_hwnd = OTHER_HWND

        self.on_sleep = user_switches_away
        self.assertFalse(self.interaction.click(150, 260))
        self.assertEqual(self.real_buttons, [])
        self.assertEqual(self.cursor, [(10, 10)])

    def test_foreground_click_with_busy_user_does_not_touch_cursor(self):
        self.foreground_hwnd = GAME_HWND
        self.user_busy = True
        self.assertFalse(self.interaction.click(150, 260))
        self.assertEqual(self.cursor_set_calls, [])
        self.assertEqual(self.real_buttons, [])

    def test_foreground_click_releases_real_button_and_restores_cursor_on_failure(self):
        self.foreground_hwnd = GAME_HWND
        self.raise_after_real_down = True
        with self.assertLogs(cursor_sync.logger.logger, level="WARNING"):
            self.assertFalse(self.interaction.click(150, 260))
        self.assertEqual(self.real_buttons, [(True, "left"), (False, "left")])
        self.assertEqual(self.cursor, [(10, 10)])
        self.assertIs(self.interaction.last_click_succeeded, False)

    def test_foreground_click_skips_activation_spoof(self):
        self.foreground_hwnd = GAME_HWND
        self.assertTrue(self.interaction.click(150, 260))
        kinds = [m[1] for m in self.messages]
        self.assertNotIn(WM_ACTIVATEAPP, kinds)
        self.assertNotIn(win32con.WM_LBUTTONDOWN, kinds)

    def test_foreground_scroll_uses_real_wheel_and_restores_cursor(self):
        self.foreground_hwnd = GAME_HWND
        self.interaction.scroll(150, 260, -1)
        self.assertEqual(self.wheels, [-1])
        self.assertEqual(self.cursor_set_calls, [(1000 + 150, 500 + 260), (10, 10)])
        self.assertEqual(self.cursor, [(10, 10)])
        self.assertEqual(self.messages_of(win32con.WM_MOUSEWHEEL), [])

    def test_background_scroll_keeps_posted_wheel(self):
        self.interaction.scroll(150, 260, -1)
        self.assertEqual(self.wheels, [])
        self.assertEqual(len(self.messages_of(win32con.WM_MOUSEWHEEL)), 1)

    def test_no_spoof_or_fake_click_when_foreground_thread_id_is_unknown(self):
        with patch.object(cursor_sync.win32process, "GetWindowThreadProcessId", return_value=(0, 0)):
            # 仍可以点击（不伪装激活），但不能发出 WM_ACTIVATEAPP(TRUE, 0)。
            self.assertTrue(self.interaction.click(150, 260))
        self.assertEqual(self.messages_of(WM_ACTIVATEAPP), [])
        self.assertEqual(len(self.messages_of(win32con.WM_LBUTTONDOWN)), 1)

    def test_user_using_input_cancels_before_touching_cursor(self):
        self.user_busy = True
        self.assertFalse(self.interaction.click(150, 260))
        self.assertEqual(self.cursor_set_calls, [])
        self.assertEqual(self.cursor, [(10, 10)])
        self.assertEqual(self.messages_of(
            WM_ACTIVATEAPP, win32con.WM_MOUSEMOVE,
            win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP), [])

    def test_user_moving_cursor_during_settle_aborts_without_click(self):
        def user_moves_cursor(_seconds):
            self.cursor[0] = (777, 888)

        self.on_sleep = user_moves_cursor
        self.assertFalse(self.interaction.click(150, 260))
        self.assertEqual(self.messages_of(win32con.WM_LBUTTONDOWN), [])
        self.assertEqual(self.messages_of(win32con.WM_LBUTTONUP), [])
        self.assertEqual(self.messages_of(win32con.WM_MOUSEMOVE), [])
        # 用户已经把光标移到别处：不抢回，也不恢复成旧位置。
        self.assertEqual(self.cursor, [(777, 888)])
        self.assertEqual(self.cursor_set_calls, [(1000 + 150, 500 + 260)])
        # 已伪装的激活状态要恢复，避免游戏一直以为处于激活态。
        self.assertEqual(len(self.messages_of(WM_ACTIVATEAPP)), 2)

    def test_button_is_released_and_cursor_restored_when_click_raises(self):
        self.raise_after_down = True
        with self.assertLogs(cursor_sync.logger.logger, level="WARNING"):
            self.assertFalse(self.interaction.click(150, 260))
        self.assertEqual(len(self.messages_of(win32con.WM_LBUTTONDOWN)), 1)
        self.assertEqual(len(self.messages_of(win32con.WM_LBUTTONUP)), 1)
        self.assertEqual(self.cursor, [(10, 10)])
        self.assertEqual(len(self.messages_of(WM_ACTIVATEAPP)), 2)
        self.assertFalse(self.interaction._spoofed_app_state)

    def test_unsupported_button_is_rejected(self):
        with self.assertRaises(ValueError):
            self.interaction.click(10, 10, key="back")
        self.assertEqual(self.messages_of(
            win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP, WM_ACTIVATEAPP), [])


class TestCursorSyncHold(CursorSyncTestBase):
    def test_mouse_down_defaults_to_center_and_keeps_app_state_until_up(self):
        self.interaction.mouse_down(key="left")
        self.assertEqual(len(self.messages_of(win32con.WM_LBUTTONDOWN)), 1)
        down = self.messages_of(win32con.WM_LBUTTONDOWN)[0]
        self.assertEqual(self.lparam_xy(down[3]), (960, 540))
        # 按下之前必须先伪装激活；此时不能已经发 FALSE。
        kinds = [m[1] for m in self.messages_of(WM_ACTIVATEAPP, win32con.WM_LBUTTONDOWN)]
        self.assertEqual(kinds, [WM_ACTIVATEAPP, win32con.WM_LBUTTONDOWN])
        self.assertEqual(self.messages_of(WM_ACTIVATEAPP)[0][2], 1)

        self.interaction.mouse_up(key="left")
        kinds = [m[1] for m in self.messages_of(
            WM_ACTIVATEAPP, win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP)]
        self.assertEqual(kinds, [
            WM_ACTIVATEAPP, win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP, WM_ACTIVATEAPP,
        ])
        self.assertEqual(self.messages_of(WM_ACTIVATEAPP)[1][2], 0)
        self.assertEqual(self.interaction._held_mouse_keys, set())

    def test_hold_is_not_interrupted_until_every_button_is_released(self):
        self.interaction.mouse_down(key="left")
        self.interaction.mouse_down(key="middle")
        self.interaction.mouse_up(key="left")
        # 还有中键按着，不能恢复激活状态。
        self.assertEqual(len(self.messages_of(WM_ACTIVATEAPP)), 1)
        self.interaction.mouse_up(key="middle")
        self.assertEqual(len(self.messages_of(WM_ACTIVATEAPP)), 2)

    def test_mouse_down_requires_supported_button(self):
        with self.assertRaises(ValueError):
            self.interaction.mouse_down(key="back")
        self.assertEqual(self.messages_of(WM_ACTIVATEAPP, win32con.WM_LBUTTONDOWN), [])

    def test_destroy_releases_still_held_button(self):
        self.interaction.mouse_down(key="left")
        self.interaction.on_destroy()
        kinds = [m[1] for m in self.messages_of(
            WM_ACTIVATEAPP, win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP)]
        self.assertEqual(kinds, [
            WM_ACTIVATEAPP, win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP, WM_ACTIVATEAPP,
        ])
        self.assertEqual(self.interaction._held_mouse_keys, set())
        # 再销毁一次不应重复发送抬起消息。
        self.interaction.on_destroy()
        self.assertEqual(len(self.messages_of(win32con.WM_LBUTTONUP)), 1)

    def test_foreground_hold_uses_real_mouse_and_releases_on_up(self):
        self.foreground_hwnd = GAME_HWND
        self.assertTrue(self.interaction.mouse_down(key="left"))
        self.assertEqual(self.real_buttons, [(True, "left")])
        self.assertEqual(self.messages_of(
            WM_ACTIVATEAPP, win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP), [])
        # 长按点默认是画面中心，真实光标放到中心屏幕点。
        self.assertEqual(self.cursor_set_calls, [(1000 + 960, 500 + 540)])
        self.assertEqual(self.interaction._held_mouse_keys, {"left"})
        self.interaction.mouse_up(key="left")
        self.assertEqual(self.real_buttons, [(True, "left"), (False, "left")])
        self.assertEqual(self.interaction._held_mouse_keys, set())
        self.assertEqual(self.interaction._held_real_keys, set())

    def test_foreground_hold_destroy_releases_real_button(self):
        self.foreground_hwnd = GAME_HWND
        self.interaction.mouse_down(key="middle")
        self.interaction.on_destroy()
        self.assertEqual(self.real_buttons, [(True, "middle"), (False, "middle")])
        self.interaction.on_destroy()
        self.assertEqual(len(self.real_buttons), 2)

    def test_foreground_hold_is_skipped_when_target_is_covered(self):
        self.foreground_hwnd = GAME_HWND
        self.point_hits = False
        self.assertFalse(self.interaction.mouse_down(key="left"))
        self.assertEqual(self.real_buttons, [])
        self.assertEqual(self.interaction._held_mouse_keys, set())

    def test_mixed_hold_modes_release_the_right_way(self):
        # 后台按下（投递消息）后再切到前台释放：真实键未按下，只发投递抬起。
        self.interaction.mouse_down(key="left")
        self.foreground_hwnd = GAME_HWND
        self.interaction.mouse_up(key="left")
        self.assertEqual(self.real_buttons, [])
        self.assertEqual(len(self.messages_of(win32con.WM_LBUTTONDOWN)), 1)
        self.assertEqual(len(self.messages_of(win32con.WM_LBUTTONUP)), 1)
        self.assertEqual(self.interaction._held_mouse_keys, set())


class TestCursorSyncAppStateSpoof(CursorSyncTestBase):
    """只伪造应用激活状态（WM_ACTIVATEAPP），绝不伪造窗口激活（WM_ACTIVATE）。"""

    def test_background_click_only_spoofs_app_state(self):
        self.assertTrue(self.interaction.click(150, 260))
        kinds = [m[1] for m in self.messages_of(
            win32con.WM_ACTIVATE, WM_ACTIVATEAPP,
            win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP)]
        self.assertEqual(kinds, [
            WM_ACTIVATEAPP, win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP, WM_ACTIVATEAPP,
        ])
        app_on, app_off = self.messages_of(WM_ACTIVATEAPP)
        self.assertEqual((app_on[0], app_on[2], app_on[3]), (GAME_HWND, 1, 77))
        self.assertEqual((app_off[0], app_off[2], app_off[3]), (GAME_HWND, 0, 77))
        self.assertEqual(self.messages_of(win32con.WM_ACTIVATE), [])
        self.assertFalse(self.interaction._spoofed_app_state)

    def test_every_background_click_activates_then_releases(self):
        self.assertTrue(self.interaction.click(150, 260))
        self.assertTrue(self.interaction.click(150, 260))
        wparams = [m[2] for m in self.messages_of(WM_ACTIVATEAPP)]
        self.assertEqual(wparams, [1, 0, 1, 0])

    def test_keyboard_and_move_never_send_window_activation(self):
        self.interaction.send_key("w")
        self.interaction.move(100, 100)
        self.interaction.input_text("ab")
        kinds = [m[1] for m in self.messages]
        self.assertNotIn(win32con.WM_ACTIVATE, kinds)
        self.assertNotIn(WM_ACTIVATEAPP, kinds)
        self.assertIn(win32con.WM_KEYDOWN, kinds)
        self.assertIn(win32con.WM_KEYUP, kinds)
        self.assertEqual(self.interaction._activated_hwnds, ())

    def test_activate_overrides_are_disabled(self):
        self.assertFalse(self.interaction.activate(GAME_HWND))
        self.assertFalse(self.interaction.deactivate(GAME_HWND))
        self.interaction.try_activate(force=True)
        self.assertEqual(self.messages, [])
        self.assertEqual(self.interaction._activated_hwnds, ())

    def test_release_spoofed_activation_sends_only_app_state_synchronously(self):
        self.interaction._app_state_enter()
        self.assertTrue(self.interaction._spoofed_app_state)
        self.messages.clear()
        self.sync_messages.clear()
        sleeps = []
        self.on_sleep = sleeps.append

        self.assertTrue(self.interaction.release_spoofed_activation())

        self.assertEqual([m[1] for m in self.messages], [WM_ACTIVATEAPP])
        self.assertEqual((self.messages[0][2], self.messages[0][3]), (0, 77))
        # 撤销消息同步送达，不再靠 sleep 等游戏处理队列。
        self.assertEqual(sleeps, [])
        self.assertEqual([m[1] for m in self.sync_messages], [WM_ACTIVATEAPP])
        self.assertFalse(self.interaction._spoofed_app_state)

        # 已经复位，再调用不应重复补发。
        self.messages.clear()
        self.sync_messages.clear()
        self.assertFalse(self.interaction.release_spoofed_activation())
        self.assertEqual(self.messages, [])

    def test_activation_and_cleanup_are_sent_synchronously_not_posted(self):
        self.assertTrue(self.interaction.click(150, 260))
        # 应用激活与撤销都走 SendMessageTimeout，进入 posted 队列的只有鼠标
        # 消息：这样它们不会被迟到的队列消息覆盖真实前台激活。
        posted_kinds = [m[1] for m in self.posted_messages]
        self.assertEqual(posted_kinds.count(win32con.WM_ACTIVATE), 0)
        self.assertEqual(posted_kinds.count(WM_ACTIVATEAPP), 0)
        self.assertEqual([m[1] for m in self.sync_messages], [WM_ACTIVATEAPP, WM_ACTIVATEAPP])
        self.assertEqual([m[2] for m in self.sync_messages], [1, 0])
        self.assertEqual([m[3] for m in self.sync_messages], [77, 77])
        self.assertTrue(all(m[4] == (win32con.SMTO_ABORTIFHUNG | win32con.SMTO_BLOCK)
                            for m in self.sync_messages))
        self.assertTrue(all(m[5] == cursor_sync.ACTIVATION_MESSAGE_TIMEOUT_MS
                            for m in self.sync_messages))

    def test_foreground_click_does_not_send_spoofed_activation(self):
        self.foreground_hwnd = GAME_HWND
        self.assertTrue(self.interaction.click(150, 260))
        self.assertEqual(self.messages_of(win32con.WM_ACTIVATE, WM_ACTIVATEAPP), [])
        self.assertEqual(self.sync_messages, [])
        self.assertFalse(self.interaction._spoofed_app_state)

    def test_activation_send_failure_does_not_break_background_click(self):
        with patch.object(cursor_sync.win32gui, "SendMessageTimeout",
                          side_effect=OSError("timed out")):
            self.assertTrue(self.interaction.click(150, 260))
        self.assertEqual(len(self.messages_of(win32con.WM_LBUTTONDOWN)), 1)
        self.assertEqual(len(self.messages_of(win32con.WM_LBUTTONUP)), 1)
        self.assertEqual(self.messages_of(win32con.WM_ACTIVATE, WM_ACTIVATEAPP), [])

    def test_release_spoofed_activation_is_noop_when_game_is_already_foreground(self):
        self.interaction._app_state_enter()
        self.messages.clear()
        self.foreground_hwnd = GAME_HWND

        self.assertFalse(self.interaction.release_spoofed_activation())

        self.assertEqual(self.messages, [])
        self.assertFalse(self.interaction._spoofed_app_state)

    def test_real_visibility_change_supersedes_spoofed_app_state(self):
        self.interaction._app_state_enter()
        self.assertTrue(self.interaction._spoofed_app_state)
        self.interaction.on_visible(True)
        self.assertFalse(self.interaction._spoofed_app_state)
        self.messages.clear()
        self.interaction._app_state_exit()
        self.assertEqual(self.messages, [])
        # 用户又切回后台后，下一次后台点击需要重新投递 WM_ACTIVATEAPP(TRUE)。
        self.foreground_hwnd = OTHER_HWND
        self.assertTrue(self.interaction.click(150, 260))
        self.assertEqual([m[2] for m in self.messages_of(WM_ACTIVATEAPP)], [1, 0])


class TestCursorSyncClassification(unittest.TestCase):
    def test_backend_is_registered_and_classified_as_background(self):
        from src.config import config

        self.assertIn(CursorSyncBackground, config["windows"]["interaction"])
        interaction = CursorSyncBackground(FakeCapture(), FakeWindow())
        self.assertTrue(is_background_interaction(interaction))
        self.assertFalse(is_foreground_interaction(interaction))

    def test_config_exposes_the_backend_under_its_class_name(self):
        from ok.device.DeviceManager import method_name
        from src.config import config

        names = [method_name(item) for item in config["windows"]["interaction"]]
        self.assertEqual(names[:2], ["Pynput", "PyDirect"])
        self.assertIn("CursorSyncBackground", names)

    def test_cursor_sync_classification_is_distinct_from_plain_post_message(self):
        from ok.device.interaction_methods.post_message import PostMessageInteraction
        from src.compat.ok_script.interactions import is_cursor_sync_interaction

        interaction = CursorSyncBackground(FakeCapture(), FakeWindow())
        self.assertTrue(is_cursor_sync_interaction(interaction))
        plain = object.__new__(PostMessageInteraction)
        self.assertTrue(is_background_interaction(plain))
        self.assertFalse(is_cursor_sync_interaction(plain))
        self.assertFalse(is_cursor_sync_interaction(None))
        self.assertFalse(is_cursor_sync_interaction(object()))

    def test_last_click_result_tracks_whether_messages_were_posted(self):
        base = CursorSyncTestBase()
        base.setUp()
        self.addCleanup(base.doCleanups)
        interaction = base.interaction
        self.assertIsNone(interaction.last_click_succeeded)
        base.user_busy = True
        self.assertFalse(interaction.click(150, 260))
        self.assertIs(interaction.last_click_succeeded, False)
        base.user_busy = False
        self.assertTrue(interaction.click(150, 260))
        self.assertIs(interaction.last_click_succeeded, True)
        base.user_busy = True
        self.assertFalse(interaction.click(150, 260))
        self.assertIs(interaction.last_click_succeeded, False)

    def test_interaction_picker_label_is_short_and_marks_it_experimental(self):
        from src.app_ui_i18n import _AppUiTranslator

        translator = _AppUiTranslator()
        for chinese, expected_description in (
            (
                True,
                "后台，实验性，兼容性待确认",
            ),
            (
                False,
                "Background, experimental, compatibility unconfirmed",
            ),
        ):
            with self.subTest(chinese=chinese), patch(
                "src.app_ui_i18n.uses_simplified_chinese_ui", return_value=chinese
            ):
                label = translator.translate("SelectInteractionListView", "CursorSyncBackground")
                self.assertIsInstance(label, str)
                parsed_title, separator, description = label.partition(" - ")
                self.assertEqual(separator, " - ")
                self.assertEqual(parsed_title, "CursorSyncBackground")
                self.assertEqual(description, expected_description)
                self.assertNotIn("Els", label)
                self.assertNotIn("移植", label)

    def test_interaction_picker_label_does_not_override_ok_script_methods(self):
        from src.app_ui_i18n import _AppUiTranslator

        translator = _AppUiTranslator()
        for chinese in (True, False):
            with self.subTest(chinese=chinese), patch(
                "src.app_ui_i18n.uses_simplified_chinese_ui", return_value=chinese
            ):
                for name in ("Pynput", "PyDirect", "PostMessage", "ChildSession"):
                    self.assertIsNone(
                        translator.translate("SelectInteractionListView", name)
                    )
                self.assertIsNone(translator.translate("OtherContext", "CursorSyncBackground"))

    def test_qt_interaction_picker_card_uses_the_project_label(self):
        import json
        import os
        import subprocess
        import sys
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        script = "\n".join(
            [
                "import json",
                "from types import SimpleNamespace",
                "from PySide6.QtWidgets import QApplication",
                "from ok.ui.qt.common.config import Language, cfg",
                "from ok.ui.qt.util.app import install_translator",
                "from ok.ui.qt.shell.connection import interaction_options",
                "from src.app_ui_i18n import install_app_ui_i18n",
                "app = QApplication([])",
                "cfg.language = Language.CHINESE_SIMPLIFIED",
                "install_translator(app)",
                "install_app_ui_i18n()",
                "names = ['Pynput', 'PyDirect', 'CursorSyncBackground']",
                "dm = SimpleNamespace(",
                "    config={},",
                "    windows_capture_config={'interaction': names},",
                "    available_interaction_methods=lambda device=None: list(names),",
                "    get_preferred_interaction=lambda: 'CursorSyncBackground',",
                ")",
                "options, index, _ = interaction_options(dm, {'device': 'windows'})",
                "print('ZH=' + json.dumps([options[0][0], options[2][:2], index], ensure_ascii=False))",
                "cfg.language = Language.ENGLISH",
                "install_translator(app)",
                "options, index, _ = interaction_options(dm, {'device': 'windows'})",
                "print('EN=' + json.dumps([options[0][0], options[2][:2], index], ensure_ascii=False))",
            ]
        )
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        zh_line = next(line for line in lines if line.startswith("ZH="))
        en_line = next(line for line in lines if line.startswith("EN="))
        zh = json.loads(zh_line[len("ZH="):])
        en = json.loads(en_line[len("EN="):])
        self.assertEqual(zh[0], "Pynput")
        self.assertEqual(zh[1][0], "CursorSyncBackground")
        self.assertEqual(zh[1][1], "后台，实验性，兼容性待确认")
        self.assertEqual(zh[2], 2)
        self.assertEqual(en[0], "Pynput")
        self.assertEqual(en[1][0], "CursorSyncBackground")
        self.assertEqual(en[1][1], "Background, experimental, compatibility unconfirmed")
        self.assertEqual(en[2], 2)


if __name__ == "__main__":
    unittest.main()
