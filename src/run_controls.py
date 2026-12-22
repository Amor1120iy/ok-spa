"""Explicit stop action for the global stop hotkey (Ctrl+Alt+F8 by default).

ok-script's run bar owns the configurable start/pause hotkey; ok-spa adds a
separate stop key.  The native registration (``RegisterHotKey`` with
``hwnd=None`` so it also fires while the game or ok-spa is unfocused) lives in
``src.compat.ok_script.run_controls_adapter.StopHotkey`` behind the
compatibility facade (``install_run_controls``).  This module keeps the
project-level policy: look up the run coordinator registered for the executor
and route the stop through it so manual pauses, MCP exclusivity and shutdown
keep their existing rules.
"""
from __future__ import annotations

from src.compat.ok_script.run_registry import (
    focus_pause_controller_for,
    run_coordinator_for,
)
from src.run_coordinator import stop_executor


def stop_tasks(executor, controller):
    """Explicit stop hotkey action; delegates to the run coordinator."""
    if executor is None:
        return False
    coordinator = run_coordinator_for(executor)
    if coordinator is not None:
        return coordinator.stop(controller)
    # Executors not yet attached to a coordinator (unit tests, early startup):
    # keep the same ownership rules and stop sequence.
    focus_controller = focus_pause_controller_for(executor)
    if focus_controller is not None:
        focus_controller.cancel_auto_resume()
    return stop_executor(executor, controller)
