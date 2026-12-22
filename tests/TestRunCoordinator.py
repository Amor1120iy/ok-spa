"""Regression tests for the single run-pause/stop coordinator."""
from __future__ import annotations

import inspect
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.compat.ok_script.executor_contract import (
    EXPECTED_OK_SCRIPT_VERSION,
    executor_contract_issues,
    installed_ok_script_version,
    start_controller_contract_issues,
    stop_sequence_issues,
)
from src.compat.ok_script.run_registry import (
    focus_pause_controller_for,
    run_coordinator_for,
    unregister_run_hooks,
)
from src.focus_pause import FocusPauseController
from src.run_controls import stop_tasks
from src.run_coordinator import (
    PAUSE_EXCLUSIVE,
    PAUSE_FOCUS,
    PAUSE_MANUAL,
    RunCoordinator,
    stop_executor,
)
from src.runtime_clock import ActiveClock, install_executor_clock
from tests.TestFocusPause import FakeExecutor, FakeTask


class StoppableTask(FakeTask):
    """Matches BaseTask.disable()/unpause() effects that matter to the executor."""

    def disable(self):
        self.enabled = False
        self.executor.current_task = None

    def unpause(self):
        self.paused = False
        # The real Task.unpause() calls executor.start().
        self.executor.start()


class RunCoordinatorTests(unittest.TestCase):
    def make(self, focus=False):
        executor = FakeExecutor()
        task = StoppableTask(executor)
        executor.current_task = task
        executor.onetime_tasks = [task]
        state = {"focus": focus}
        coordinator = RunCoordinator(
            executor,
            window_getter=lambda _executor: state["focus"],
            clock=ActiveClock(executor.time),
        )
        self.addCleanup(unregister_run_hooks, executor)
        executor.controller = coordinator
        return executor, task, coordinator, state

    def test_focus_controller_is_a_thin_adapter_for_one_coordinator(self):
        executor = FakeExecutor()
        controller = FocusPauseController(
            executor,
            window_getter=lambda _executor: True,
            clock=ActiveClock(executor.time),
        )
        self.addCleanup(unregister_run_hooks, executor)
        self.assertIs(run_coordinator_for(executor), controller.coordinator)
        self.assertIs(focus_pause_controller_for(executor), controller)
        self.assertIs(controller.clock, controller.coordinator.clock)
        self.assertIs(run_coordinator_for(executor).executor, executor)
        # No project state is attached to the framework executor object.
        self.assertFalse(hasattr(executor, "_run_coordinator"))
        self.assertFalse(hasattr(executor, "_focus_pause_controller"))

    def test_pause_reasons_report_owned_focus_and_external_holds(self):
        executor, _task, coordinator, state = self.make(focus=True)
        self.assertEqual(coordinator.pause_reasons(), frozenset())

        state["focus"] = False
        self.assertTrue(coordinator.tick())
        self.assertEqual(coordinator.pause_reasons(), frozenset({PAUSE_FOCUS}))

        state["focus"] = True
        self.assertTrue(coordinator.tick())
        self.assertEqual(coordinator.pause_reasons(), frozenset())

        # An external pause is visible as "manual" and is never claimed.
        executor.pause()
        self.assertEqual(coordinator.pause_reasons(), frozenset({PAUSE_MANUAL}))
        self.assertFalse(coordinator.auto_paused)

        executor.paused = False
        executor.exclusive_owner = "mcp:test"
        self.assertIn(PAUSE_EXCLUSIVE, coordinator.pause_reasons())

    def test_stop_during_focus_pause_never_auto_resumes_when_focus_returns(self):
        executor, task, coordinator, state = self.make(focus=False)
        self.assertTrue(coordinator.tick())
        self.assertTrue(coordinator.auto_paused)
        self.assertTrue(coordinator.clock.paused)

        # F8 while unfocused: the coordinator owns cancelling the focus pause,
        # disabling tasks, and re-asserting the manual pause.
        self.assertTrue(stop_tasks(executor, None))
        self.assertFalse(task.enabled)
        self.assertFalse(coordinator.auto_paused)
        self.assertTrue(executor.paused)
        self.assertTrue(coordinator.clock.paused)
        self.assertEqual(executor.start_calls, [True])  # only Task.unpause()
        self.assertEqual(coordinator.pause_reasons(), frozenset({PAUSE_MANUAL}))

        frozen = coordinator.clock.now()
        state["focus"] = True
        for _ in range(3):
            executor.time.value += 10.0
            self.assertFalse(coordinator.tick())
        self.assertEqual(executor.start_calls, [True])
        self.assertTrue(executor.paused)
        self.assertTrue(coordinator.clock.paused)
        self.assertEqual(coordinator.clock.now(), frozen)

    def test_stop_hotkey_ignores_exclusive_owner_and_shutdown(self):
        executor, task, coordinator, _state = self.make(focus=False)
        coordinator.tick()
        executor.exclusive_owner = "mcp:test"
        self.assertFalse(stop_tasks(executor, None))
        self.assertTrue(task.enabled)
        executor.exclusive_owner = None
        executor.exit_event.set()
        self.assertFalse(stop_tasks(executor, None))
        self.assertTrue(task.enabled)


class TestExecutorContract(unittest.TestCase):
    """Pins the ok-script 3.0.31 TaskExecutor surface ok-spa adapts to.

    If ok-script is upgraded and these fail, re-verify runtime_clock.py and
    run_coordinator.py against the new public API before relaxing the guard.
    """

    def test_installed_ok_script_matches_the_pinned_contract_version(self):
        self.assertEqual(EXPECTED_OK_SCRIPT_VERSION, "3.0.31")
        self.assertEqual(installed_ok_script_version(), EXPECTED_OK_SCRIPT_VERSION)

    def test_ok_script_executor_exposes_the_guarded_members(self):
        from ok.core.start_controller import StartController
        from ok.task.task import BaseTask
        from ok.task.TaskExecutor import TaskExecutor

        for name in (
            "sleep",
            "next_frame",
            "trigger_sleep",
            "next_task",
            "pause",
            "start",
            "blocked_by_pause",
        ):
            self.assertTrue(callable(getattr(TaskExecutor, name, None)), name)
        self.assertIsInstance(getattr(TaskExecutor, "exclusive_owner", None), property)
        executor_init = inspect.getsource(TaskExecutor.__init__)
        for name in (
            "paused",
            "exit_event",
            "debug_mode",
            "current_task",
            "trigger_tasks",
            "onetime_tasks",
            "basic_options",
        ):
            self.assertIn(f"self.{name} =", executor_init, name)

        for name in ("disable", "unpause"):
            self.assertTrue(callable(getattr(BaseTask, name, None)), name)
        self.assertIsInstance(getattr(BaseTask, "enabled", None), property)
        self.assertIn("self._enabled =", inspect.getsource(BaseTask.__init__))

        self.assertTrue(callable(getattr(StartController, "cancel_start", None)))
        self.assertIn("self.starting =", inspect.getsource(StartController.__init__))

    def test_fake_executors_satisfy_the_contract(self):
        self.assertEqual(executor_contract_issues(FakeExecutor()), [])
        executor = FakeExecutor()
        executor.current_task = StoppableTask(executor)
        executor.onetime_tasks = [executor.current_task]
        self.assertEqual(stop_sequence_issues(executor, None), [])

    def test_missing_members_are_reported_by_name(self):
        executor = FakeExecutor()
        executor.current_task = FakeTask(executor)
        self.assertEqual(executor_contract_issues(executor), [])
        issues = stop_sequence_issues(executor, None)
        self.assertTrue(any("current_task.disable" in issue for issue in issues), issues)
        self.assertTrue(any("onetime_tasks[0].unpause" in issue for issue in issues), issues)

        controller = SimpleNamespace(starting=False)
        controller_issues = start_controller_contract_issues(controller)
        self.assertEqual(controller_issues, ["start_controller.cancel_start() is not callable"])

        broken = SimpleNamespace(paused=False)
        self.assertTrue(any("exclusive_owner" in issue for issue in executor_contract_issues(broken)))

    def test_clock_install_refuses_an_executor_without_the_contract(self):
        class ForeignExecutor:
            def __init__(self):
                self.paused = False
                self.sleep_calls = []
                self.next_frame_calls = []

            def sleep(self, timeout):
                self.sleep_calls.append(timeout)

            def next_frame(self, time_out=6):
                self.next_frame_calls.append(time_out)
                return None

        executor = ForeignExecutor()
        original_sleep = executor.sleep
        with patch("src.runtime_clock.logger") as logger:
            self.assertFalse(install_executor_clock(executor, ActiveClock()))
        self.assertTrue(logger.error.called)
        self.assertIn("contract mismatch", logger.error.call_args.args[0])
        self.assertEqual(executor.sleep, original_sleep)
        self.assertNotIn("_automation_clock", vars(executor))
        self.assertNotIn("_automation_clock_hooks", vars(executor))

    def test_clock_install_rolls_back_when_the_executor_rejects_hooks(self):
        executor = FakeExecutor()
        original_sleep = executor.sleep
        original_next_frame = executor.next_frame
        original_trigger_sleep = executor.trigger_sleep
        original_next_task = executor.next_task

        class Rejecting(FakeExecutor):
            @property
            def _automation_clock_hooks(self):
                return False

            @_automation_clock_hooks.setter
            def _automation_clock_hooks(self, value):
                raise AttributeError("hooks are read-only")

        rejecting = Rejecting()
        original_rejecting_sleep = rejecting.sleep
        with patch("src.runtime_clock.logger") as logger:
            self.assertFalse(install_executor_clock(rejecting, ActiveClock()))
        self.assertTrue(logger.error.called)
        self.assertIn("rejected the clock hooks", logger.error.call_args.args[0])
        self.assertEqual(rejecting.sleep, original_rejecting_sleep)
        self.assertEqual(rejecting.next_frame.__func__, original_next_frame.__func__)
        self.assertEqual(rejecting.trigger_sleep.__func__, original_trigger_sleep.__func__)
        self.assertEqual(rejecting.next_task.__func__, original_next_task.__func__)
        self.assertNotIn("_automation_clock", vars(rejecting))
        self.assertFalse(vars(rejecting).get("_automation_clock_hooks", False))
        # The real executor keeps working with its original framework methods.
        self.assertEqual(executor.sleep, original_sleep)
        self.assertEqual(executor.next_frame, original_next_frame)
        self.assertEqual(executor.trigger_sleep, original_trigger_sleep)
        self.assertEqual(executor.next_task, original_next_task)

    def test_stop_sequence_refuses_before_pausing_when_task_controls_are_missing(self):
        executor = FakeExecutor()
        with patch("src.run_coordinator.logger") as logger:
            self.assertFalse(stop_executor(executor, None))
        self.assertTrue(logger.error.called)
        self.assertIn("explicit stop skipped", logger.error.call_args.args[0])
        self.assertEqual(executor.pause_calls, [])
        self.assertTrue(executor.current_task.enabled)
        self.assertFalse(executor.paused)

    def test_coordinator_degrades_to_noop_without_the_contract(self):
        executor = SimpleNamespace(paused=False)
        with patch("src.run_coordinator.logger") as logger:
            coordinator = RunCoordinator(executor, window_getter=lambda _executor: False)
        self.assertTrue(logger.error.called)
        self.assertIn("focus pause and explicit stop disabled", logger.error.call_args.args[0])
        self.assertFalse(coordinator.available)
        self.assertFalse(coordinator.tick())
        self.assertFalse(coordinator.stop())
        self.assertFalse(coordinator.auto_paused)
        self.assertEqual(coordinator.pause_reasons(), frozenset())
        self.assertNotIn("_automation_clock_hooks", vars(executor))


class TriggerSchedulerPauseTests(unittest.TestCase):
    """A pause during the trigger poll must not strand the executor thread."""

    class DueTrigger:
        enabled = True

        def should_trigger(self):
            return True

    def make_executor(self, interval_ms=1):
        from ok.task.TaskExecutor import TaskExecutor

        executor = object.__new__(TaskExecutor)
        executor.paused = True
        executor.debug_mode = False
        executor.exit_event = threading.Event()
        executor.current_task = None
        executor.onetime_task_queue = []
        executor.onetime_tasks = []
        executor.trigger_tasks = [self.DueTrigger()]
        executor.trigger_task_index = 0
        executor.basic_options = {"Trigger Interval": interval_ms}
        executor.lock = threading.Lock()
        executor.thread = threading.current_thread()
        executor._exclusive_owner = None
        executor._job_queue = []
        executor._wake_condition = threading.Condition()
        executor._wake_version = 0
        return executor

    def test_paused_scheduler_returns_no_trigger_task_without_framework_sleep(self):
        executor = self.make_executor()
        clock = ActiveClock()
        self.assertTrue(install_executor_clock(executor, clock))
        started = time.monotonic()
        self.assertEqual(executor.next_task(), (None, False, False))
        self.assertLess(time.monotonic() - started, 0.2)
        self.assertTrue(clock.paused)

    def test_pause_during_trigger_delay_ends_wait_and_skips_due_trigger(self):
        executor = self.make_executor(interval_ms=500)
        clock = ActiveClock()
        self.assertTrue(install_executor_clock(executor, clock))
        executor.paused = False
        clock.resume()
        result = []
        worker = threading.Thread(
            target=lambda: result.append(executor.next_task()), daemon=True
        )
        worker.start()
        time.sleep(0.03)
        clock.pause()
        executor.paused = True
        worker.join(timeout=0.3)
        self.assertFalse(worker.is_alive(), "scheduler stuck behind pause")
        self.assertEqual(result, [(None, False, False)])

    def test_unpaused_scheduler_still_honours_trigger_interval(self):
        executor = self.make_executor(interval_ms=20)
        clock = ActiveClock()
        self.assertTrue(install_executor_clock(executor, clock))
        executor.paused = False
        clock.resume()
        started = time.monotonic()
        task, cycled, is_trigger = executor.next_task()
        elapsed = time.monotonic() - started
        self.assertIs(task, executor.trigger_tasks[0])
        self.assertTrue(cycled)
        self.assertTrue(is_trigger)
        self.assertGreaterEqual(elapsed, 0.015)
        self.assertLess(elapsed, 0.3)


if __name__ == "__main__":
    unittest.main()
