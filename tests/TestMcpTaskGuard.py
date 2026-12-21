import importlib
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ok.task.exceptions import ExecutorBusyException, TaskDisabledException

from src.combat_input import CombatInputCoordinator
from src.mcp_task_guard import install_mcp_task_guard


class TestMcpTaskGuard(unittest.TestCase):
    def setUp(self):
        self.executor_module = importlib.import_module("ok.task.TaskExecutor")
        self.TaskExecutor = self.executor_module.TaskExecutor
        self.original = self.TaskExecutor.acquire_exclusive
        self.original_release = self.TaskExecutor.release_exclusive
        self.original_prepare = self.TaskExecutor._prepare_task_for_run
        self.guard_module = importlib.import_module("src.mcp_task_guard")
        self.combat_input = CombatInputCoordinator()
        self.combat_input_patcher = patch.object(
            self.guard_module, "combat_input", self.combat_input
        )
        self.combat_input_patcher.start()
        self.release_held_inputs = Mock()
        self.release_held_inputs_patcher = patch.object(
            self.guard_module, "release_held_inputs", self.release_held_inputs
        )
        self.release_held_inputs_patcher.start()
        self.communicate = Mock()
        self.communicate_patcher = patch.object(
            self.executor_module, "communicate", self.communicate
        )
        self.communicate_patcher.start()

    def tearDown(self):
        self.TaskExecutor.acquire_exclusive = self.original
        self.TaskExecutor.release_exclusive = self.original_release
        self.TaskExecutor._prepare_task_for_run = self.original_prepare
        self.communicate_patcher.stop()
        self.release_held_inputs_patcher.stop()
        self.combat_input_patcher.stop()

    def make_executor(self, tasks=(), trigger_tasks=()):
        executor = self.TaskExecutor.__new__(self.TaskExecutor)
        executor.lock = threading.Lock()
        executor._exclusive_owner = None
        executor._job_queue = []
        executor.current_job = None
        executor.onetime_tasks = list(tasks)
        executor.trigger_tasks = list(trigger_tasks)
        executor.device_manager = SimpleNamespace(interaction=None)
        executor.is_executor_thread = lambda: False
        executor._wake_executor = Mock()
        return executor

    def test_rejects_mcp_before_stopping_a_queued_one_time_task(self):
        task = Mock(enabled=True, running=False)
        executor = self.make_executor([task])
        queued = Mock(owner="mcp:earlier")
        queued.future = Mock()
        executor._job_queue = [queued]
        install_mcp_task_guard()

        with self.assertRaises(ExecutorBusyException) as raised:
            executor.acquire_exclusive("mcp:run-1")

        self.assertEqual(
            raised.exception.owner,
            "an active one-time task; turn it off before using MCP",
        )
        self.assertIsNone(executor._exclusive_owner)
        self.assertEqual(executor._job_queue, [queued])
        task.disable.assert_not_called()
        queued.future.cancel.assert_not_called()
        executor._wake_executor.assert_not_called()
        self.communicate.executor_exclusive.emit.assert_not_called()
        self.assertTrue(self.combat_input.can_drive("any trigger"))
        self.release_held_inputs.assert_not_called()

    def test_running_task_also_blocks_even_if_its_enabled_flag_is_clear(self):
        for enabled, running in ((False, True), (True, True)):
            with self.subTest(enabled=enabled, running=running):
                task = Mock(enabled=enabled, running=running)
                executor = self.make_executor([task])
                install_mcp_task_guard()
                with self.assertRaises(ExecutorBusyException):
                    executor.acquire_exclusive("mcp:run-1")
                self.assertIsNone(executor._exclusive_owner)
                task.disable.assert_not_called()

    def test_enabled_or_running_trigger_does_not_block_mcp(self):
        for enabled, running in ((True, False), (False, True), (True, True)):
            with self.subTest(enabled=enabled, running=running):
                self.communicate.reset_mock()
                trigger = Mock(enabled=enabled, running=running)
                executor = self.make_executor(trigger_tasks=[trigger])
                install_mcp_task_guard()

                self.assertTrue(executor.acquire_exclusive("mcp:run-1"))

                self.assertEqual(executor._exclusive_owner, "mcp:run-1")
                self.assertFalse(self.combat_input.can_drive(trigger))
                trigger.disable.assert_not_called()
                self.release_held_inputs.assert_called_once_with(executor)
                executor._wake_executor.assert_called_once_with()
                self.communicate.executor_exclusive.emit.assert_called_once_with(
                    "mcp:run-1"
                )
                self.assertTrue(executor.release_exclusive("mcp:run-1"))
                self.assertTrue(self.combat_input.can_drive(trigger))
                self.release_held_inputs.reset_mock()

    def test_exclusive_mcp_pauses_active_trigger_and_release_resumes_it(self):
        trigger = Mock(enabled=True, running=True)
        executor = self.make_executor(trigger_tasks=[trigger])
        executor.current_task = trigger
        executor.current_job = None
        executor.debug_mode = False
        executor.paused = False
        executor.is_executor_thread = lambda: True
        install_mcp_task_guard()

        self.assertTrue(executor.acquire_exclusive("mcp:run-1"))
        self.assertFalse(self.combat_input.can_drive(trigger))
        with self.assertRaises(TaskDisabledException):
            executor.check_enabled(check_pause=False)
        self.assertTrue(trigger.enabled)
        trigger.disable.assert_not_called()

        self.assertTrue(executor.release_exclusive("mcp:run-1"))
        self.assertIsNone(executor._exclusive_owner)
        self.assertTrue(self.combat_input.can_drive(trigger))
        executor.check_enabled(check_pause=False)
        self.assertTrue(trigger.enabled)
        trigger.disable.assert_not_called()
        self.communicate.executor_exclusive.emit.assert_called_with(None)

    def test_mcp_acquisition_suspends_held_attack_before_releasing_owner(self):
        class Attacker:
            def __init__(self):
                self.held = True
                self.suspensions = 0

            def suspend_attack_for_prompt(self):
                self.suspensions += 1
                self.held = False
                return True

        attacker = Attacker()
        self.combat_input.bind_attacker(attacker)
        executor = self.make_executor(trigger_tasks=[attacker])
        install_mcp_task_guard()

        self.assertTrue(executor.acquire_exclusive("mcp:run-1"))

        self.assertFalse(attacker.held)
        self.assertEqual(attacker.suspensions, 1)
        self.assertFalse(self.combat_input.can_drive(attacker))
        self.release_held_inputs.assert_called_once_with(executor)

        self.assertTrue(executor.release_exclusive("mcp:run-1"))
        self.assertTrue(self.combat_input.can_drive(attacker))
        self.assertEqual(attacker.suspensions, 1)
        self.assertEqual(self.release_held_inputs.call_count, 1)

    def test_wrong_owner_release_does_not_drop_mcp_input_hold(self):
        executor = self.make_executor()
        install_mcp_task_guard()
        self.assertTrue(executor.acquire_exclusive("mcp:run-1"))

        self.assertFalse(executor.release_exclusive("mcp:another-run"))

        self.assertEqual(executor._exclusive_owner, "mcp:run-1")
        self.assertFalse(self.combat_input.can_drive("trigger"))
        self.assertTrue(executor.release_exclusive("mcp:run-1"))
        self.assertTrue(self.combat_input.can_drive("trigger"))

    def test_disabled_trigger_does_not_block_mcp(self):
        trigger = Mock(enabled=False, running=False)
        executor = self.make_executor(trigger_tasks=[trigger])
        install_mcp_task_guard()

        self.assertTrue(executor.acquire_exclusive("mcp:run-1"))
        self.assertEqual(executor._exclusive_owner, "mcp:run-1")
        trigger.disable.assert_not_called()

    def test_idle_executor_keeps_normal_mcp_acquisition_and_cleanup(self):
        idle = Mock(enabled=False, running=False)
        executor = self.make_executor([idle])
        owned = Mock(owner="mcp:run-1")
        owned.future = Mock()
        stale = Mock(owner="other")
        stale.future = Mock()
        executor._job_queue = [stale, owned]
        current = Mock(owner="other")
        current._cancel_requested = Mock()
        executor.current_job = current
        install_mcp_task_guard()

        self.assertTrue(executor.acquire_exclusive("mcp:run-1"))

        self.assertEqual(executor._exclusive_owner, "mcp:run-1")
        self.assertEqual(executor._job_queue, [owned])
        stale.future.cancel.assert_called_once_with()
        owned.future.cancel.assert_not_called()
        current._cancel_requested.set.assert_called_once_with()
        executor._wake_executor.assert_called_once_with()
        self.communicate.executor_exclusive.emit.assert_called_once_with("mcp:run-1")
        idle.disable.assert_not_called()

    def test_same_owner_is_idempotent_even_if_a_task_is_waiting(self):
        task = Mock(enabled=True, running=False)
        executor = self.make_executor([task])
        executor._exclusive_owner = "mcp:run-1"
        install_mcp_task_guard()

        self.assertFalse(executor.acquire_exclusive("mcp:run-1"))

        self.assertEqual(executor._exclusive_owner, "mcp:run-1")
        task.disable.assert_not_called()
        executor._wake_executor.assert_not_called()

    def test_other_exclusive_owner_still_reports_framework_busy_error(self):
        executor = self.make_executor()
        executor._exclusive_owner = "manual"
        install_mcp_task_guard()

        with self.assertRaises(ExecutorBusyException) as raised:
            executor.acquire_exclusive("mcp:run-1")

        self.assertEqual(raised.exception.owner, "manual")
        self.assertEqual(executor._exclusive_owner, "manual")

    def test_non_mcp_owner_stays_with_the_framework_implementation(self):
        calls = []

        def delegate(executor, owner):
            calls.append((executor, owner))
            return "framework-result"

        self.TaskExecutor.acquire_exclusive = delegate
        install_mcp_task_guard()
        executor = self.make_executor()

        self.assertEqual(executor.acquire_exclusive("ui"), "framework-result")
        self.assertEqual(calls, [(executor, "ui")])

    def test_installation_is_idempotent(self):
        install_mcp_task_guard()
        first = self.TaskExecutor.acquire_exclusive
        install_mcp_task_guard()
        self.assertIs(self.TaskExecutor.acquire_exclusive, first)

    def test_mcp_jobs_skip_game_focus_during_preparation(self):
        install_mcp_task_guard()
        executor = self.make_executor()
        interaction = Mock()
        executor.device_manager.interaction = interaction
        executor._exclusive_owner = "mcp:run-1"
        executor.current_job = SimpleNamespace(owner="mcp:run-1", name="mcp:run_code")

        executor._prepare_task_for_run(is_trigger_task=False)

        interaction.on_run.assert_not_called()

    def test_idle_mcp_screenshot_also_skips_game_focus(self):
        install_mcp_task_guard()
        executor = self.make_executor()
        interaction = Mock()
        executor.device_manager.interaction = interaction
        executor.current_job = SimpleNamespace(owner=None, name="mcp:screenshot")

        executor._prepare_task_for_run(is_trigger_task=False)

        interaction.on_run.assert_not_called()

    def test_normal_task_still_gets_normal_focus_preparation(self):
        install_mcp_task_guard()
        executor = self.make_executor()
        interaction = Mock()
        executor.device_manager.interaction = interaction
        executor.current_job = SimpleNamespace(owner=None, name="manual task")

        executor._prepare_task_for_run(is_trigger_task=False)

        interaction.on_run.assert_called_once_with()

    def test_trigger_tasks_never_get_one_time_focus_preparation(self):
        install_mcp_task_guard()
        executor = self.make_executor()
        interaction = Mock()
        executor.device_manager.interaction = interaction
        executor.current_job = SimpleNamespace(owner=None, name="manual task")

        executor._prepare_task_for_run(is_trigger_task=True)

        interaction.on_run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
