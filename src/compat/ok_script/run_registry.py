"""Project-side registry for the run-control collaborators of an executor.

Why this exists
---------------
ok-script 3.0.31 ``TaskExecutor`` has no extension point for run-control
collaborators.  ok-spa's focus-pause controller, its run coordinator and the
run-toggle notifier used to store themselves on framework objects as
``executor._run_coordinator`` / ``executor._focus_pause_controller`` /
``run_bar._run_toggle_notifier``.  Those names are not part of ok-script: a
future framework release or another plugin could silently collide with them.

The registry keeps the same identity relationships without adding attributes
to framework objects.  It is plain bookkeeping only; it never touches
ok-script.  Callers:

* ``src.run_coordinator.RunCoordinator`` registers itself in ``__init__``.
* ``src.focus_pause.FocusPauseController`` registers itself after creating its
  coordinator.
* ``src.run_controls.stop_tasks`` looks both up.
* ``src.run_state_notify`` keeps its notifier in ``run_state_notifiers``.

Entries hold a strong reference to the executor so its ``id`` cannot be reused
while the entry exists; ``unregister_run_hooks`` / ``set_run_state_notifier``
with ``None`` remove them.  One executor exists per application run, so the
map is tiny.
"""
from __future__ import annotations

import threading

_LOCK = threading.RLock()
_coordinators: dict[int, tuple[object, object]] = {}
_focus_pause_controllers: dict[int, tuple[object, object]] = {}
_run_state_notifiers: dict[int, tuple[object, object]] = {}


def _register(table, executor, value):
    with _LOCK:
        table[id(executor)] = (executor, value)


def _lookup(table, executor):
    if executor is None:
        return None
    with _LOCK:
        entry = table.get(id(executor))
    if entry is None:
        return None
    owner, value = entry
    if owner is not executor:
        # A stale entry from an executor whose id was reused.
        return None
    return value


def register_run_coordinator(executor, coordinator):
    """Associate ``coordinator`` with ``executor``."""
    if executor is not None:
        _register(_coordinators, executor, coordinator)


def run_coordinator_for(executor):
    """Return the run coordinator registered for ``executor``, if any."""
    return _lookup(_coordinators, executor)


def register_focus_pause_controller(executor, controller):
    """Associate ``controller`` with ``executor``."""
    if executor is not None:
        _register(_focus_pause_controllers, executor, controller)


def focus_pause_controller_for(executor):
    """Return the focus-pause controller registered for ``executor``, if any."""
    return _lookup(_focus_pause_controllers, executor)


def unregister_run_hooks(executor):
    """Drop all run-control collaborators of ``executor``."""
    if executor is None:
        return
    with _LOCK:
        _coordinators.pop(id(executor), None)
        _focus_pause_controllers.pop(id(executor), None)


def set_run_state_notifier(run_bar, notifier):
    """Remember ``notifier`` for ``run_bar`` (``None`` removes it)."""
    if run_bar is None:
        return
    with _LOCK:
        if notifier is None:
            _run_state_notifiers.pop(id(run_bar), None)
        else:
            _run_state_notifiers[id(run_bar)] = (run_bar, notifier)


def run_state_notifier_for(run_bar):
    """Return the run-toggle notifier installed on ``run_bar``, if any."""
    if run_bar is None:
        return None
    with _LOCK:
        entry = _run_state_notifiers.get(id(run_bar))
    if entry is None or entry[0] is not run_bar:
        return None
    return entry[1]
