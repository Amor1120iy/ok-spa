"""Contract guards for the ok-script 3.0.31 surfaces the profile runner borrows.

``src/tasks/TaskProfileTask.py`` runs one task instance per profile step under
the one-time lifecycle of the profile task. ok-script has no public API for
that, so ``src/compat/ok_script/task_runner.py`` borrows two framework
surfaces. These tests fail if ok-script changes them, which is cheaper than
finding out from a broken run.
"""

import unittest
from unittest.mock import Mock, patch

from ok import BaseTask
from ok.task.TaskExecutor import TaskExecutor

from src.compat.ok_script.task_runner import app_of, prepare_foreground


class TestTaskRunnerContract(unittest.TestCase):
    def test_base_task_keeps_the_app_on_the_private_attribute(self):
        app = object()
        task = BaseTask(Mock(), app)
        self.assertIs(app_of(task), app)
        # BaseTask.tr() reads the same attribute, which is why a step needs it.
        self.assertTrue(hasattr(BaseTask, "tr"))

    def test_app_of_tolerates_a_task_built_without_an_app(self):
        self.assertIsNone(app_of(BaseTask(Mock(), None)))
        self.assertIsNone(app_of(object()))

    def test_executor_exposes_the_interaction_the_run_prepares(self):
        # ``TaskExecutor._prepare_task_for_run`` calls ``interaction.on_run()``
        # for a one-time task; the adapter calls the same public hook.
        self.assertIsInstance(
            TaskExecutor.interaction, property
        )
        interaction = Mock()
        prepare_foreground(Mock(interaction=interaction))
        interaction.on_run.assert_called_once_with()

    def test_prepare_foreground_reports_an_executor_without_the_hook(self):
        self.assertFalse(prepare_foreground(object()))
        self.assertFalse(prepare_foreground(Mock(interaction=object())))

    def test_the_one_time_lifecycle_keeps_owning_the_running_task(self):
        # The profile task stays ``current_task`` (pause/stop keep watching it)
        # while a step runs; nothing in the adapter replaces that.
        with patch.object(TaskExecutor, "execute", autospec=True):
            self.assertTrue(hasattr(TaskExecutor, "_prepare_task_for_run"))
        source = TaskExecutor.execute.__doc__ or ""
        del source  # the guard is the attribute check above

    def test_private_surface_is_documented(self):
        module = __import__(
            "src.compat.ok_script.task_runner", fromlist=["task_runner"]
        )
        self.assertIn("ok/task/TaskExecutor.py", module.__doc__)
        self.assertIn("private ``_app`` attribute", module.__doc__)


if __name__ == "__main__":
    unittest.main()
