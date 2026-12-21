import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ok import TriggerTask

from src.compat.ok_script import trigger_contract as contract
from src.compat.ok_script.trigger_contract import (
    enable_trigger_task,
    fresh_frame_contract_issues,
    fresh_frame_supported,
    reset_trigger_contract_cache,
    trigger_enable_contract_issues,
)
from src.tasks.fresh_frame import FreshFrameMixin
from src.tasks.GameTriggerTask import GameTriggerTask


def _make_task(enabled=False):
    task = object.__new__(GameTriggerTask)
    task._enabled = enabled
    task.config = {'_enabled': enabled}
    task.capture_config = None
    task.info = {}
    task._executor = Mock()
    return task


class TestTriggerContracts(unittest.TestCase):
    def test_real_installation_matches_both_contracts(self):
        self.assertEqual(trigger_enable_contract_issues(), [])
        self.assertEqual(fresh_frame_contract_issues(), [])

    def test_contracts_pin_the_members_the_adapters_replace(self):
        self.assertIn("self.executor.interaction.on_run", contract._ENABLE_CALLS)
        self.assertIn("self.executor.enqueue_onetime_task", contract._ENABLE_CALLS)
        self.assertIn("communicate.task.emit", contract._ENABLE_CALLS)
        self.assertEqual(contract._TRIGGER_ENABLE_ASSIGNMENTS,
                         ("self.config['_enabled'] = True",))
        self.assertEqual(contract._TRIGGER_DISABLE_ASSIGNMENTS,
                         ("self.config['_enabled'] = False",))
        self.assertIn("self.method.get_frame", contract._NEXT_FRAME_CALLS)
        self.assertIn("self._frame = frame", contract._NEXT_FRAME_ASSIGNMENTS)
        self.assertEqual(contract._EXECUTE_CONDITIONS,
                         ("cycled or self._frame is None",))
        self.assertEqual(contract._BASE_FRAME_RETURNS,
                         ("self.executor.frame",))

    def test_version_mismatch_reports_only_the_version(self):
        self.assertEqual(
            trigger_enable_contract_issues(version='3.0.32'),
            ["ok-script version is '3.0.32'; expected '3.0.31'"],
        )
        self.assertEqual(
            fresh_frame_contract_issues(version='3.0.32'),
            ["ok-script version is '3.0.32'; expected '3.0.31'"],
        )

    def test_unknown_installed_version_is_reported(self):
        with patch.object(contract, 'installed_ok_script_version', return_value=None):
            self.assertEqual(
                trigger_enable_contract_issues(),
                ["ok-script version is None; expected '3.0.31'"],
            )
            self.assertEqual(
                fresh_frame_contract_issues(),
                ["ok-script version is None; expected '3.0.31'"],
            )

    def test_shape_check_reports_signature_call_assignment_condition_and_return(self):
        def sample(self, value):
            if value:
                self.calls_something()
                self.result = value
            return self.value

        issues = contract._shape_issues(
            'sample', sample,
            signature='(self)',
            calls=('self.missing_call',),
            assignments=('self.result = other',),
            conditions=('not value',),
            returns=('self.other',),
        )
        self.assertIn('sample signature is (self, value); expected (self)', issues)
        self.assertIn('sample no longer calls self.missing_call()', issues)
        self.assertIn('sample no longer assigns self.result = other', issues)
        self.assertIn("sample no longer tests 'not value'", issues)
        self.assertIn('sample no longer returns self.other', issues)

        matching = contract._shape_issues(
            'sample', sample,
            signature='(self, value)',
            calls=('self.calls_something',),
            assignments=('self.result = value',),
            conditions=('value',),
            returns=('self.value',),
        )
        self.assertEqual(matching, [])

    def test_shape_check_turns_uninspectable_functions_into_issues(self):
        issues = contract._shape_issues('builtin', len, signature='(self)')
        self.assertEqual(len(issues), 1)
        self.assertTrue(issues[0].startswith('builtin source is unavailable'))

    def test_trigger_enable_detects_a_changed_upstream_flow(self):
        with patch.object(contract, '_ENABLE_CALLS',
                          contract._ENABLE_CALLS + ('self.new_side_effect',)):
            issues = trigger_enable_contract_issues()
        self.assertIn(
            'BaseTask.enable no longer calls self.new_side_effect()', issues
        )

    def test_trigger_enable_detects_a_missing_trigger_override(self):
        with patch.object(contract.TriggerTask, 'enable', contract.BaseTask.enable):
            issues = trigger_enable_contract_issues()
        self.assertIn('TriggerTask.enable is no longer a separate override', issues)

    def test_fresh_frame_detects_changed_executor_cache_semantics(self):
        with patch.object(contract, '_EXECUTE_CONDITIONS', ('always',)):
            issues = fresh_frame_contract_issues()
        self.assertIn(
            "TaskExecutor.execute no longer tests 'always'", issues
        )
        with patch.object(contract, '_NEXT_FRAME_CALLS',
                          contract._NEXT_FRAME_CALLS + ('self.extra_capture',)):
            issues = fresh_frame_contract_issues()
        self.assertIn(
            'TaskExecutor.next_frame no longer calls self.extra_capture()', issues
        )


class TestEnableTriggerAdapter(unittest.TestCase):
    def test_adapter_enables_without_focusing_and_keeps_the_stock_flow(self):
        task = _make_task()
        with (
            patch.object(contract, 'communicate') as communicate,
            patch.object(contract, 'logger') as logger,
        ):
            enable_trigger_task(task)
        task.executor.interaction.on_run.assert_not_called()
        task.executor.enqueue_onetime_task.assert_called_once_with(task)
        self.assertTrue(task._enabled)
        self.assertTrue(task.config['_enabled'])
        self.assertEqual(task.info, {})
        communicate.task.emit.assert_called_once_with(task)
        logger.info.assert_called_once_with(f'enabled task {task}')

    def test_adapter_enabling_twice_only_emits_and_saves(self):
        task = _make_task(enabled=True)
        with (
            patch.object(contract, 'communicate') as communicate,
            patch.object(contract, 'logger') as logger,
        ):
            enable_trigger_task(task)
        task.executor.interaction.on_run.assert_not_called()
        task.executor.enqueue_onetime_task.assert_not_called()
        self.assertTrue(task.config['_enabled'])
        communicate.task.emit.assert_called_once_with(task)
        logger.info.assert_not_called()

    def test_stock_trigger_enable_still_focuses_the_game(self):
        task = _make_task()
        with patch('ok.task.task.communicate') as communicate:
            TriggerTask.enable(task)
        task.executor.interaction.on_run.assert_called_once_with()
        task.executor.enqueue_onetime_task.assert_called_once_with(task)
        self.assertTrue(task._enabled)
        self.assertTrue(task.config['_enabled'])
        communicate.task.emit.assert_called_once_with(task)

    def test_adapter_falls_back_to_stock_enable_on_contract_mismatch(self):
        task = _make_task()
        stock_enable = Mock()
        with (
            patch.object(contract, 'trigger_enable_contract_issues',
                         return_value=['BaseTask.enable no longer calls x()']),
            patch.object(contract, 'TriggerTask', SimpleNamespace(enable=stock_enable)),
            patch.object(contract, 'communicate') as communicate,
            patch.object(contract, 'logger') as logger,
        ):
            enable_trigger_task(task)
        stock_enable.assert_called_once_with(task)
        communicate.task.emit.assert_not_called()
        task.executor.enqueue_onetime_task.assert_not_called()
        self.assertFalse(task._enabled)
        self.assertEqual(logger.error.call_count, 1)
        message = logger.error.call_args.args[0]
        self.assertIn('contract mismatch', message)
        self.assertIn('BaseTask.enable no longer calls x()', message)

    def test_adapter_falls_back_when_the_real_upstream_flow_drifted(self):
        task = _make_task()
        stock_enable = Mock()
        with (
            patch.object(contract, '_ENABLE_CALLS',
                         contract._ENABLE_CALLS + ('self.new_side_effect',)),
            patch.object(contract.TriggerTask, 'enable', stock_enable),
            patch.object(contract, 'communicate'),
            patch.object(contract, 'logger') as logger,
        ):
            enable_trigger_task(task)
        stock_enable.assert_called_once_with(task)
        self.assertIn('self.new_side_effect', logger.error.call_args.args[0])

    def test_game_trigger_enable_records_the_switch_event(self):
        task = _make_task()
        with (
            patch('src.tasks.GameTriggerTask.enable_trigger_task') as adapter,
            patch('src.tasks.GameTriggerTask.record_diagnostic') as diagnostic,
        ):
            task.enable()
        adapter.assert_called_once_with(task)
        diagnostic.assert_called_once()
        self.assertEqual(diagnostic.call_args.args[1:], ('task_enabled',))
        self.assertEqual(diagnostic.call_args.kwargs, {
            'was_enabled': False, 'enabled': False, 'trigger': True,
        })


class TestFreshFrameAdapter(unittest.TestCase):
    def setUp(self):
        reset_trigger_contract_cache()

    def tearDown(self):
        reset_trigger_contract_cache()

    def test_supported_result_is_cached(self):
        with patch.object(contract, 'fresh_frame_contract_issues',
                          return_value=[]) as issues:
            self.assertTrue(fresh_frame_supported())
            self.assertTrue(fresh_frame_supported())
        issues.assert_called_once_with()

    def test_mismatch_is_logged_once_and_falls_back(self):
        with (
            patch.object(contract, 'fresh_frame_contract_issues',
                         return_value=["TaskExecutor.execute no longer tests 'x'"]),
            patch.object(contract, 'logger') as logger,
        ):
            self.assertFalse(fresh_frame_supported())
            self.assertFalse(fresh_frame_supported())
        self.assertEqual(logger.error.call_count, 1)
        message = logger.error.call_args.args[0]
        self.assertIn('contract mismatch', message)
        self.assertIn("TaskExecutor.execute no longer tests 'x'", message)

    def test_reset_forgets_the_cached_result(self):
        with patch.object(contract, 'fresh_frame_contract_issues',
                          return_value=['drift']) as issues:
            with patch.object(contract, 'logger'):
                self.assertFalse(fresh_frame_supported())
            reset_trigger_contract_cache()
            self.assertFalse(fresh_frame_supported())
        self.assertEqual(issues.call_count, 2)

    def test_mixin_reads_a_new_frame_through_the_public_api(self):
        class Task(FreshFrameMixin):
            pass

        sentinel = object()
        executor = Mock()
        executor.next_frame.return_value = sentinel
        task = Task()
        task.executor = executor
        with patch('src.tasks.fresh_frame.fresh_frame_supported', return_value=True):
            self.assertIs(task.frame, sentinel)
        executor.next_frame.assert_called_once_with(time_out=1.0)

    def test_mixin_falls_back_to_cached_frame_when_contract_drifts(self):
        class Task(FreshFrameMixin):
            pass

        sentinel = object()
        executor = Mock()
        executor.frame = sentinel
        task = Task()
        task.executor = executor
        with patch('src.tasks.fresh_frame.fresh_frame_supported', return_value=False):
            self.assertIs(task.frame, sentinel)
        executor.next_frame.assert_not_called()

    def test_mixin_without_executor_returns_none(self):
        class Task(FreshFrameMixin):
            pass

        self.assertIsNone(Task().frame)


if __name__ == '__main__':
    unittest.main()
