"""Application hooks that run when ok-script constructs its App and main window.

Start-controller adapters are installed from ``__init__`` (which ok-script
calls while constructing ``App``, after ``og.app`` exists), and window-scoped
UI adapters plus the run-control monitors/timers are installed when the main
window is shown.  All of them go through the ok-script compatibility facade
(``src.compat.ok_script``); this class only wires them to the lifecycle and
sets the tasks page filter.
"""
from __future__ import annotations

from PySide6.QtCore import QObject


class Globals(QObject):

    def __init__(self, exit_event):
        super().__init__()
        from src.compat.ok_script import install_start_controller

        install_start_controller()

    def on_show_main_window(self, window):
        from src.app_icon import apply_icon
        from src.compat.ok_script import install_run_controls, install_window

        apply_icon(window)
        install_window(window)
        install_run_controls(self)
        if window.tasks_page is not None:
            from ok.ui.qt.tasks.tasks_page import KIND_ALL
            from src.trigger_branches import TriggerBranches

            page = window.tasks_page
            window.trigger_branches = TriggerBranches(page)
            # The framework remembers the last filter tab, but every launch should
            # start on All so trigger-only tasks are not hidden by an old selection.
            page.state["filter"] = KIND_ALL
            page.set_filter(KIND_ALL)
