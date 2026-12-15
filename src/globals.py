from PySide6.QtCore import QObject, QTimer

from ok import Logger

logger = Logger.get_logger(__name__)


class Globals(QObject):

    def __init__(self, exit_event):
        super().__init__()
        from ok import og
        from src.resolution import install_resolution_check

        install_resolution_check(og.app.start_controller)

    def on_show_main_window(self, window):
        from src.app_icon import apply_icon
        from src.run_controls import StopHotkey

        apply_icon(window)
        if not hasattr(self, 'connection_timer'):
            from ok import og
            from src.connection import ConnectionMonitor

            self.connection = ConnectionMonitor(og.executor, og.app.start_controller)
            self.connection_timer = QTimer(self)
            self.connection_timer.timeout.connect(self.connection.tick)
            self.connection_timer.start(2000)
        if not hasattr(self, 'stop_hotkey'):
            self.stop_hotkey = StopHotkey()
            if not self.stop_hotkey.install():
                logger.error('Could not register Ctrl+Alt+F8; check for a global hotkey conflict.')
        if window.tasks_page is not None:
            from src.trigger_branches import TriggerBranches

            window.trigger_branches = TriggerBranches(window.tasks_page)
