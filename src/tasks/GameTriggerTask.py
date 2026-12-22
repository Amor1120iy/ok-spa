from ok import TriggerTask
from src.compat.ok_script.trigger_contract import enable_trigger_task
from src.diagnostic_log import record_diagnostic
from src.tasks.robust_feature import RobustFeatureMixin
from src.task_diagnostics import TaskDiagnosticsMixin
from src.task_ui_i18n import LocalizedTaskMixin


class GameTriggerTask(TaskDiagnosticsMixin, RobustFeatureMixin, LocalizedTaskMixin, TriggerTask):
    """Trigger task whose on/off switch never brings the game forward.

    ok-script 3.0.31 ``BaseTask.enable()`` always calls
    ``executor.interaction.on_run()``, which focuses the game window.  A
    trigger switch only starts background polling, so the enable flow is
    adapted in ``src/compat/ok_script/trigger_contract.py``.  The adapter is
    contract guarded and falls back to the stock method when ok-script's
    enable flow changes.
    """

    def enable(self):
        was_enabled = bool(self._enabled)
        enable_trigger_task(self)
        record_diagnostic(
            self, 'task_enabled', was_enabled=was_enabled,
            enabled=bool(self._enabled), trigger=True,
        )
