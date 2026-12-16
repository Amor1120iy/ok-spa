import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src import auto_start
from src.quick_launch import AUTO_START_KEY, game_launch_option


class TestAutoStart(unittest.TestCase):
    def setUp(self):
        self.window = SimpleNamespace(hwnd=7, pos_valid=False, is_child_session=False)
        self.device = {'device': 'windows', 'real_hwnd': 7, 'connected': True}
        self.manager = SimpleNamespace(hwnd_window=self.window, get_preferred_device=lambda: self.device)
        self.executor = SimpleNamespace(
            exit_event=Mock(is_set=Mock(return_value=False)),
            exclusive_owner=None,
            paused=True,
            device_manager=self.manager,
        )
        self.controller = SimpleNamespace(starting=False, start=Mock())
        self.enabled = lambda: True

    def monitor(self, enabled=None):
        return auto_start.AutoStartMonitor(self.executor, self.controller, enabled or self.enabled)

    def test_starts_once_when_game_window_first_becomes_available(self):
        monitor = self.monitor()
        self.assertFalse(monitor.tick())
        self.window.pos_valid = True
        self.assertTrue(monitor.tick())
        self.assertEqual(self.controller.start.call_count, 1)
        self.assertFalse(monitor.tick())
        self.assertEqual(self.controller.start.call_count, 1)

    def test_restored_minimized_window_presses_start_again(self):
        # The framework pauses on minimize and never resumes by itself.
        monitor = self.monitor()
        self.window.pos_valid = True
        monitor.tick()
        self.executor.paused = True
        self.window.pos_valid = False   # minimized
        self.assertFalse(monitor.tick())
        self.window.pos_valid = True    # restored
        self.assertTrue(monitor.tick())
        self.assertEqual(self.controller.start.call_count, 2)

    def test_manual_pause_while_window_stays_available_is_respected(self):
        self.executor.paused = False
        self.window.pos_valid = True
        monitor = self.monitor()
        self.assertFalse(monitor.tick())
        self.executor.paused = True     # user pressed the run-bar switch
        self.assertFalse(monitor.tick())
        self.assertFalse(monitor.tick())
        self.controller.start.assert_not_called()

    def test_disabled_switch_waits_until_enabled_again(self):
        state = {'enabled': False}
        self.window.pos_valid = True
        monitor = self.monitor(lambda: state['enabled'])
        self.assertFalse(monitor.tick())
        self.controller.start.assert_not_called()
        state['enabled'] = True
        self.assertTrue(monitor.tick())
        self.controller.start.assert_called_once_with()

    def test_busy_executor_consumes_the_edge(self):
        self.window.pos_valid = True
        monitor = self.monitor()
        self.executor.exclusive_owner = 'MCP'
        self.assertFalse(monitor.tick())
        self.executor.exclusive_owner = None
        self.assertFalse(monitor.tick())
        self.controller.start.assert_not_called()

    def test_starting_controller_consumes_the_edge(self):
        self.window.pos_valid = True
        self.controller.starting = True
        monitor = self.monitor()
        self.assertFalse(monitor.tick())
        self.controller.starting = False
        self.assertFalse(monitor.tick())
        self.controller.start.assert_not_called()

    def test_active_executor_needs_no_start(self):
        self.window.pos_valid = True
        self.executor.paused = False
        monitor = self.monitor()
        self.assertFalse(monitor.tick())
        self.executor.paused = True
        self.assertFalse(monitor.tick())
        self.controller.start.assert_not_called()

    def test_ignores_other_devices_and_missing_window(self):
        self.window.pos_valid = True
        self.device = {'device': 'adb', 'real_hwnd': 7, 'connected': True}
        monitor = self.monitor()
        self.assertFalse(monitor.tick())
        self.device = {'device': 'windows', 'real_hwnd': 7, 'connected': True}
        self.manager.hwnd_window = None
        self.assertFalse(monitor.tick())
        self.controller.start.assert_not_called()

    def test_shutdown_and_errors_do_not_start(self):
        self.window.pos_valid = True
        self.executor.exit_event.is_set.return_value = True
        monitor = self.monitor()
        self.assertFalse(monitor.tick())
        self.executor.exit_event.is_set.return_value = False
        self.controller.start.side_effect = RuntimeError('boom')
        with patch.object(auto_start.logger, 'error') as error:
            self.assertFalse(monitor.tick())
        error.assert_called_once()
        self.controller.start.assert_called_once_with()

    def test_records_auto_start_event(self):
        self.window.pos_valid = True
        monitor = self.monitor()
        with patch.object(auto_start, 'record_event') as record:
            self.assertTrue(monitor.tick())
        record.assert_called_once_with('auto_start', 'requested')

    def test_enabled_reads_the_game_launch_option(self):
        config = Mock(get=Mock(return_value=False))
        with patch('ok.og', SimpleNamespace(global_config=SimpleNamespace(get_config=Mock(return_value=config)))):
            self.assertFalse(auto_start.auto_start_enabled())
        config.get.assert_called_once_with(AUTO_START_KEY, True)
        with patch('ok.og', SimpleNamespace(global_config=SimpleNamespace(
                get_config=Mock(side_effect=RuntimeError('no config'))))):
            self.assertTrue(auto_start.auto_start_enabled())

    def test_default_setting_is_on(self):
        self.assertIs(game_launch_option.default_config[AUTO_START_KEY], True)
        self.assertIn(AUTO_START_KEY, game_launch_option.config_description)


if __name__ == '__main__':
    unittest.main()
