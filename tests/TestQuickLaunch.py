import base64
import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src import quick_launch as ql


def _decrypt(data: bytes) -> bytes:
    from cryptography.hazmat.primitives import padding
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    ciphertext = base64.b64decode(data) if not isinstance(data, (bytes, bytearray)) else base64.b64decode(data)
    decryptor = Cipher(algorithms.AES(ql._KEY), modes.CBC(ql._IV)).decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    unpadder = padding.PKCS7(128).unpadder()
    return unpadder.update(padded) + unpadder.finalize()


class TestQuickLaunch(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.temp.name, 'Silver Palace')
        self.win64 = os.path.join(self.root, 'SilverPalace', 'Binaries', 'Win64')
        os.makedirs(self.win64)
        self.exe = os.path.join(self.win64, ql.SHIPPING_EXE_NAME)
        with open(self.exe, 'wb') as f:
            f.write(b'MZ')

    def tearDown(self):
        self.temp.cleanup()

    def test_normalize_paths(self):
        self.assertEqual(os.path.normcase(ql.normalize_game_exe(self.exe)), os.path.normcase(self.exe))
        self.assertEqual(os.path.normcase(ql.normalize_game_exe(self.root)), os.path.normcase(self.exe))
        self.assertEqual(os.path.normcase(ql.normalize_game_exe(f'"{self.root}"')), os.path.normcase(self.exe))
        shell = os.path.join(self.root, 'SilverPalaceClient.exe')
        with open(shell, 'wb') as f:
            f.write(b'MZ')
        self.assertEqual(os.path.normcase(ql.normalize_game_exe(shell)), os.path.normcase(self.exe))
        self.assertEqual(os.path.normcase(ql.normalize_game_exe(self.win64)), os.path.normcase(self.exe))
        self.assertIsNone(ql.normalize_game_exe(os.path.join(self.temp.name, 'missing.exe')))
        empty = os.path.join(self.temp.name, 'empty')
        os.makedirs(empty)
        self.assertIsNone(ql.normalize_game_exe(empty))

    def test_launch_plan_matches_launcher_handshake(self):
        counter = iter(range(1, 20))
        plan = ql.build_launch_plan(
            self.exe, now=1700000000, new_id=lambda: f'{next(counter):032x}')
        self.assertEqual(plan.exe_path, os.path.abspath(self.exe))
        self.assertEqual(plan.game_dir, os.path.abspath(self.root))
        self.assertTrue(plan.section_name.startswith('SilverPalace_'))
        self.assertEqual(len(plan.section_name), len('SilverPalace_') + 32)
        self.assertLessEqual(len(plan.payload), 0x800)

        self.assertEqual(_decrypt(plan.key_arg.encode('ascii')).decode('utf-8'), plan.section_name)
        obj = json.loads(_decrypt(plan.payload).decode('utf-8'))
        self.assertEqual(obj['InstallDir'], os.path.abspath(self.root))
        self.assertEqual(obj['env'], 'official_cn_release')
        self.assertEqual(obj['SubPlatform'], 'windows_release')
        self.assertEqual(obj['ClickId'], f'{4:032x}')
        self.assertEqual(obj['DeviceUDID'], f'{5:032x}')
        fields = obj['Ticket'].split('|')
        self.assertEqual(len(fields), 5)
        self.assertEqual(fields[0], '1700000000')
        self.assertEqual(fields[1:4], [f'{i:032x}' for i in (1, 2, 3)])
        self.assertEqual(fields[-1], ql._TICKET_TAIL)
        self.assertEqual(plan.argv[0], plan.exe_path)
        self.assertEqual(plan.argv[1], 'SilverPalace')
        self.assertTrue(plan.argv[2].startswith('-Key='))

    def _controller(self):
        return SimpleNamespace(
            start_device=Mock(return_value='original'),
            _wait_until_started_window_stable=Mock(return_value=True),
            _wait_until_device_ready=Mock(return_value=True),
            _launch_arguments=Mock(return_value=None),
            resize_to_requested_size=Mock(),
        )

    @patch.object(ql, 'communicate')
    @patch.object(ql, 'launch_game')
    @patch.object(ql, 'is_game_running', return_value=False)
    @patch.object(ql, 'resolve_game_exe', return_value='X:/Shipping.exe')
    def test_start_button_uses_quick_launch(self, resolve, running, launch, communicate):
        controller = self._controller()
        ql.install_game_launch(controller)
        with patch.object(__import__('ok').og, 'device_manager', SimpleNamespace(
                    get_preferred_device=lambda: {'device': 'windows', 'connected': False},
                    uses_child_session=lambda: False)):
            self.assertTrue(controller.start_device(initial_refresh_done=True))
        resolve.assert_called_once()
        launch.assert_called_once_with('X:/Shipping.exe', None)
        controller._wait_until_started_window_stable.assert_called_once_with()
        controller._wait_until_device_ready.assert_called_once_with()
        controller.resize_to_requested_size.assert_called_once_with()
        communicate.starting_emulator.emit.assert_called_with(True, None, 0)

    @patch.object(ql, 'communicate')
    @patch.object(ql, 'launch_game')
    @patch.object(ql, 'is_game_running', return_value=False)
    def test_launch_error_is_shown(self, running, launch, communicate):
        controller = self._controller()
        ql.install_game_launch(controller)
        with patch.object(__import__('ok').og, 'device_manager', SimpleNamespace(
                    get_preferred_device=lambda: {'device': 'windows', 'connected': False},
                    uses_child_session=lambda: False)), \
             patch.object(ql, 'resolve_game_exe', side_effect=ql.QuickLaunchError('bad path')):
            self.assertFalse(controller.start_device())
        communicate.starting_emulator.emit.assert_called_once_with(True, 'bad path', 0)
        controller._wait_until_started_window_stable.assert_not_called()

    @patch.object(ql, 'launch_game')
    @patch.object(ql, 'is_game_running', return_value=False)
    def test_connected_or_child_session_delegates(self, running, launch):
        controller = self._controller()
        ql.install_game_launch(controller)
        for device in (
                {'device': 'windows', 'connected': True},
                {'device': 'adb', 'connected': False}):
            with patch.object(__import__('ok').og, 'device_manager', SimpleNamespace(
                        get_preferred_device=lambda d=device: d,
                        uses_child_session=lambda: False)):
                self.assertEqual(controller.start_device(initial_refresh_done=True), 'original')
        with patch.object(__import__('ok').og, 'device_manager', SimpleNamespace(
                    get_preferred_device=lambda: {'device': 'windows', 'connected': False},
                    uses_child_session=lambda: True)):
            self.assertEqual(controller.start_device(), 'original')
        launch.assert_not_called()

    @patch.object(ql, 'communicate')
    @patch.object(ql, 'launch_game')
    @patch.object(ql, 'resolve_game_exe')
    @patch.object(ql, 'restore_game_window', return_value=12345)
    @patch.object(ql, 'is_game_running', return_value=True)
    def test_running_game_is_restored_instead_of_relaunched(
            self, running, restore, resolve, launch, communicate):
        controller = self._controller()
        ql.install_game_launch(controller)
        with patch.object(__import__('ok').og, 'device_manager', SimpleNamespace(
                    get_preferred_device=lambda: {'device': 'windows', 'connected': False},
                    uses_child_session=lambda: False)):
            self.assertTrue(controller.start_device(initial_refresh_done=True))
        restore.assert_called_once_with()
        resolve.assert_not_called()
        launch.assert_not_called()
        controller._wait_until_started_window_stable.assert_called_once_with()
        controller._wait_until_device_ready.assert_called_once_with()
        communicate.starting_emulator.emit.assert_called_with(True, None, 0)

    @patch.object(ql, 'communicate')
    @patch.object(ql, 'launch_game')
    @patch.object(ql, 'resolve_game_exe', return_value='X:/Shipping.exe')
    @patch.object(ql, 'restore_game_window', return_value=0)
    @patch.object(ql, 'is_game_running', side_effect=[True, True, False])
    @patch.object(ql.time, 'sleep')
    def test_exiting_game_is_relaunched_after_old_process_exits(
            self, sleep, running, restore, resolve, launch, communicate):
        controller = self._controller()
        ql.install_game_launch(controller)
        with patch.object(__import__('ok').og, 'device_manager', SimpleNamespace(
                    get_preferred_device=lambda: {'device': 'windows', 'connected': False},
                    uses_child_session=lambda: False)):
            self.assertTrue(controller.start_device(initial_refresh_done=True))
        resolve.assert_called_once()
        launch.assert_called_once_with('X:/Shipping.exe', None)
        self.assertEqual(restore.call_count, 2)
        sleep.assert_called_once()
        controller._wait_until_started_window_stable.assert_called_once_with()
        controller._wait_until_device_ready.assert_called_once_with()
        communicate.starting_emulator.emit.assert_called_with(True, None, 0)

    @patch.object(ql, 'communicate')
    @patch.object(ql, 'launch_game')
    @patch.object(ql, 'resolve_game_exe', return_value='X:/Shipping.exe')
    @patch.object(ql, 'restore_game_window', side_effect=[0, 0, 12345])
    @patch.object(ql, 'is_game_running', return_value=True)
    @patch.object(ql.time, 'sleep')
    def test_window_appearing_while_old_process_is_closing_is_restored(
            self, sleep, running, restore, resolve, launch, communicate):
        controller = self._controller()
        ql.install_game_launch(controller)
        with patch.object(__import__('ok').og, 'device_manager', SimpleNamespace(
                    get_preferred_device=lambda: {'device': 'windows', 'connected': False},
                    uses_child_session=lambda: False)):
            self.assertTrue(controller.start_device(initial_refresh_done=True))
        self.assertEqual(restore.call_count, 3)
        sleep.assert_called_once()
        resolve.assert_not_called()
        launch.assert_not_called()
        controller._wait_until_started_window_stable.assert_called_once_with()
        controller._wait_until_device_ready.assert_called_once_with()
        communicate.starting_emulator.emit.assert_called_with(True, None, 0)

    @patch.object(ql.time, 'sleep')
    @patch.object(ql, '_RUNNING_GAME_RESTORE_GRACE', 0)
    @patch.object(ql, 'communicate')
    @patch.object(ql, 'launch_game')
    @patch.object(ql, 'resolve_game_exe', return_value='X:/Shipping.exe')
    @patch.object(ql, 'restore_game_window', return_value=0)
    @patch.object(ql, 'is_game_running', return_value=True)
    def test_running_game_without_window_after_grace_is_not_relaunched(
            self, running, restore, resolve, launch, communicate, sleep):
        controller = self._controller()
        ql.install_game_launch(controller)
        with patch.object(__import__('ok').og, 'device_manager', SimpleNamespace(
                    get_preferred_device=lambda: {'device': 'windows', 'connected': False},
                    uses_child_session=lambda: False)):
            self.assertTrue(controller.start_device(initial_refresh_done=True))
        self.assertEqual(restore.call_count, 2)
        sleep.assert_not_called()
        resolve.assert_not_called()
        launch.assert_not_called()
        controller._wait_until_started_window_stable.assert_called_once_with()
        controller._wait_until_device_ready.assert_called_once_with()
        communicate.starting_emulator.emit.assert_called_with(True, None, 0)

    @patch.object(ql, 'restore_game_window', return_value=0)
    @patch.object(ql, 'is_game_running', return_value=True)
    def test_connected_running_game_restores_before_delegating(self, running, restore):
        controller = self._controller()
        ql.install_game_launch(controller)
        with patch.object(__import__('ok').og, 'device_manager', SimpleNamespace(
                    get_preferred_device=lambda: {'device': 'windows', 'connected': True},
                    uses_child_session=lambda: False)):
            self.assertEqual(controller.start_device(initial_refresh_done=True), 'original')
        restore.assert_called_once_with()

    @patch.object(ql, 'restore_game_window', return_value=12345)
    @patch.object(ql, 'is_game_running', return_value=True)
    def test_taskless_connected_start_does_not_restore_or_focus(self, running, restore):
        controller = self._controller()
        controller.starting = True
        controller._active_task = None
        original = controller.start_device
        ql.install_game_launch(controller)
        with patch.object(__import__('ok').og, 'device_manager', SimpleNamespace(
                    get_preferred_device=lambda: {'device': 'windows', 'connected': True},
                    uses_child_session=lambda: False)):
            self.assertEqual(controller.start_device(initial_refresh_done=True), 'original')
        restore.assert_not_called()
        running.assert_not_called()
        original.assert_called_once_with(initial_refresh_done=True)

    @patch.object(ql, 'communicate')
    @patch.object(ql, 'launch_game')
    @patch.object(ql, 'resolve_game_exe', return_value='X:/Shipping.exe')
    @patch.object(ql, 'is_game_running', return_value=False)
    def test_taskless_run_switch_launches_missing_game(self, running, resolve, launch, communicate):
        controller = self._controller()
        controller.starting = True
        controller._active_task = None
        ql.install_game_launch(controller)
        with patch.object(__import__('ok').og, 'device_manager', SimpleNamespace(
                    get_preferred_device=lambda: {'device': 'windows', 'connected': False},
                    uses_child_session=lambda: False)):
            self.assertTrue(controller.start_device(initial_refresh_done=True))
        running.assert_called_once()
        resolve.assert_called_once()
        launch.assert_called_once_with('X:/Shipping.exe', None)
        controller._wait_until_started_window_stable.assert_called_once()
        controller._wait_until_device_ready.assert_called_once()

    @patch.object(ql, 'communicate')
    @patch.object(ql, 'launch_game')
    @patch.object(ql, 'is_game_running', return_value=False)
    @patch.object(ql, 'resolve_game_exe', return_value='X:/Shipping.exe')
    def test_explicit_task_disconnected_start_keeps_quick_launch(
            self, resolve, running, launch, communicate):
        controller = self._controller()
        controller.starting = True
        controller._active_task = object()
        ql.install_game_launch(controller)
        with patch.object(__import__('ok').og, 'device_manager', SimpleNamespace(
                    get_preferred_device=lambda: {'device': 'windows', 'connected': False},
                    uses_child_session=lambda: False)):
            self.assertTrue(controller.start_device(initial_refresh_done=True))
        resolve.assert_called_once()
        launch.assert_called_once_with('X:/Shipping.exe', None)

    @unittest.skipUnless(os.name == 'nt', 'Windows window APIs')
    def test_find_game_window_matches_process_even_when_minimized(self):
        windows = {101: 42, 202: 42, 303: 99, 404: 42}
        classes = {101: 'UnrealWindow', 202: 'ConsoleWindowClass', 303: 'UnrealWindow',
                   404: 'UnityWndClass'}
        fake_gui = SimpleNamespace(
            EnumWindows=lambda callback, _: [callback(hwnd, None) for hwnd in windows],
            GetClassName=lambda hwnd: classes[hwnd],
        )
        fake_process = SimpleNamespace(GetWindowThreadProcessId=lambda hwnd: (0, windows[hwnd]))
        with patch.object(ql, '_game_process_ids', return_value={42}), \
             patch.dict(sys.modules, {'win32gui': fake_gui, 'win32process': fake_process}):
            self.assertEqual(ql.find_game_window(), 101)

    @unittest.skipUnless(os.name == 'nt', 'Windows window APIs')
    def test_restore_game_window_restores_minimized_window(self):
        calls = []
        foreground = {'hwnd': 0}
        fake_gui = SimpleNamespace(
            IsIconic=lambda hwnd: True,
            ShowWindow=lambda hwnd, cmd: calls.append(('ShowWindow', hwnd, cmd)),
            BringWindowToTop=lambda hwnd: calls.append(('BringWindowToTop', hwnd)),
            SetForegroundWindow=lambda hwnd: (calls.append(('SetForegroundWindow', hwnd)),
                                              foreground.__setitem__('hwnd', hwnd)),
            GetForegroundWindow=lambda: foreground['hwnd'],
            SetWindowPos=lambda hwnd, insert, *_: calls.append(('SetWindowPos', hwnd, insert)),
            IsWindowVisible=lambda hwnd: True,
        )
        fake_con = SimpleNamespace(
            SW_RESTORE=9, SW_SHOW=5, SWP_NOMOVE=2, SWP_NOSIZE=1, SWP_SHOWWINDOW=64,
            HWND_TOPMOST=-1, HWND_NOTOPMOST=-2, VK_MENU=18, KEYEVENTF_KEYUP=2,
        )
        fake_api = SimpleNamespace(keybd_event=lambda *_: calls.append(('keybd_event',)))
        with patch.object(ql, 'find_game_window', return_value=123), \
             patch.dict(sys.modules, {'win32gui': fake_gui, 'win32con': fake_con,
                                      'win32api': fake_api}):
            self.assertEqual(ql.restore_game_window(), 123)
        self.assertIn(('ShowWindow', 123, 9), calls)
        self.assertIn(('SetForegroundWindow', 123), calls)

    @patch.object(ql, 'discover_game_exe', return_value=None)
    def test_configured_bad_path_does_not_fall_back(self, discover):
        with patch.object(ql, '_configured_game_path', return_value='Z:/missing'):
            with self.assertRaises(ql.QuickLaunchError):
                ql.resolve_game_exe()
        discover.assert_not_called()
