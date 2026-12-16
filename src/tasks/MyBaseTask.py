from ok import BaseTask
from src.task_diagnostics import TaskDiagnosticsMixin


class MyBaseTask(TaskDiagnosticsMixin, BaseTask):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)



