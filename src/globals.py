from PySide6.QtCore import QObject

from ok import Logger

logger = Logger.get_logger(__name__)


class Globals(QObject):

    def __init__(self, exit_event):
        super().__init__()

    def on_show_main_window(self, window):
        if window.tasks_page is not None:
            from src.trigger_branches import TriggerBranches

            window.trigger_branches = TriggerBranches(window.tasks_page)
