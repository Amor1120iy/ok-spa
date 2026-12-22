"""Contract checks for the ok-script 3.0.31 executor hooks ok-spa relies on.

Why this adapter exists
-----------------------
ok-script 3.0.31 exposes no public way to:

* make ``TaskExecutor.sleep``/``next_frame`` measure only active time while a
  foreground task is paused.  The framework's own ``sleep`` keeps a wall-clock
  deadline and returns as soon as a pause ends, which would turn a still-valid
  screenshot timeout into an immediate failure after a focus pause.
  ``src/runtime_clock.py`` therefore wraps ``executor.sleep``/``next_frame``
  with ``types.MethodType`` and keeps its own ``_automation_clock`` /
  ``_automation_clock_hooks`` attributes (these two are project-added, not
  upstream fields).
* keep the trigger scheduler responsive during a pause.  ok-script 3.0.31's
  ``next_task`` calls ``trigger_sleep`` between polls, and ``trigger_sleep``
  delegates to the framework ``sleep`` which blocks until unpause.  While
  paused that strands the executor thread behind its job queue.  The same
  clock adapter therefore also wraps ``trigger_sleep`` and ``next_task`` so
  scheduler delays end on pause and no trigger task is started while paused.
* stop only the enabled one-time tasks and stay manually paused.
  ``TaskExecutor.stop()`` sets ``exit_event`` and shuts the whole application
  down, and ``Task.unpause()`` calls ``executor.start()`` again.  The only
  public actuator is ``pause()``, so ``src/run_coordinator.py`` pauses,
  disables/unpauses the one-time tasks and pauses again, reading
  ``exclusive_owner``, ``exit_event``, ``onetime_tasks``, ``current_task`` and
  ``start_controller.starting`` to respect manual pauses, MCP exclusivity and
  an in-progress launch.

The functions below validate the shape those two modules depend on *before*
they mutate or pause anything.  Callers fail closed with a clear log message
instead of half-installing wrappers or raising ``AttributeError`` later.
``tests/TestRunCoordinator.py::TestExecutorContract`` pins ok-script 3.0.31
and the members checked here; on upgrade let that contract test fail first.

Removal conditions: when ok-script offers a public pause-aware timing hook
(for example ``executor.attach_clock(...)``) delete ``runtime_clock``'s method
wrapping; when it offers a public "stop one-time tasks, keep the application
paused" action delete the manual stop sequence in ``run_coordinator``.  This
module is only imported by ``src/runtime_clock.py`` and
``src/run_coordinator.py``.
"""
from __future__ import annotations

import importlib.metadata

EXPECTED_OK_SCRIPT_VERSION = "3.0.31"

# Instance state and methods read or wrapped by runtime_clock/run_coordinator.
_EXECUTOR_ATTRIBUTES = (
    "paused",
    "exclusive_owner",
    "current_task",
    "exit_event",
    "onetime_tasks",
    "trigger_tasks",
    "debug_mode",
    "basic_options",
)
_EXECUTOR_METHODS = (
    "sleep",
    "next_frame",
    "trigger_sleep",
    "next_task",
    "pause",
    "start",
    "blocked_by_pause",
)
_TASK_MEMBERS = ("enabled", "disable", "unpause")


def installed_ok_script_version():
    """Return the installed ok-script distribution version, or ``None``."""
    try:
        return importlib.metadata.version("ok-script")
    except importlib.metadata.PackageNotFoundError:
        return None


def _attribute_issue(subject, label, name):
    try:
        present = hasattr(subject, name)
    except Exception as exc:  # a property raising is just as broken for us
        return f"{label}.{name} could not be read ({exc})"
    if not present:
        return f"{label}.{name} is missing"
    return None


def _task_control_issues(task, label):
    issues = []
    for name in _TASK_MEMBERS:
        issue = _attribute_issue(task, label, name)
        if issue:
            issues.append(issue)
        elif name != "enabled" and not callable(getattr(task, name, None)):
            issues.append(f"{label}.{name}() is not callable")
    return issues


def executor_contract_issues(executor):
    """Return the TaskExecutor members ``executor`` is missing, if any.

    This is the shape ``src/runtime_clock.py`` needs before it attaches the
    pause-aware clock and the shape the coordinator reads on every tick.
    """
    issues = []
    for name in _EXECUTOR_ATTRIBUTES:
        issue = _attribute_issue(executor, "executor", name)
        if issue:
            issues.append(issue)
    for name in _EXECUTOR_METHODS:
        issue = _attribute_issue(executor, "executor", name)
        if issue:
            issues.append(issue)
        elif not callable(getattr(executor, name, None)):
            issues.append(f"executor.{name}() is not callable")
    exit_event = getattr(executor, "exit_event", None)
    if exit_event is not None and not callable(getattr(exit_event, "is_set", None)):
        issues.append("executor.exit_event.is_set() is missing")
    elif exit_event is not None and not callable(getattr(exit_event, "wait", None)):
        issues.append("executor.exit_event.wait() is missing")
    current_task = getattr(executor, "current_task", None)
    if current_task is not None:
        issue = _attribute_issue(current_task, "executor.current_task", "paused")
        if issue:
            issues.append(issue)
    return issues


def start_controller_contract_issues(controller):
    """Return the StartController members the stop sequence needs, if any."""
    issues = []
    issue = _attribute_issue(controller, "start_controller", "starting")
    if issue:
        issues.append(issue)
    if not callable(getattr(controller, "cancel_start", None)):
        issues.append("start_controller.cancel_start() is not callable")
    return issues


def stop_sequence_issues(executor, controller=None):
    """Return everything that would make the manual stop sequence unsafe."""
    issues = list(executor_contract_issues(executor))
    current_task = getattr(executor, "current_task", None)
    if current_task is not None:
        issues.extend(_task_control_issues(current_task, "executor.current_task"))
    onetime_tasks = getattr(executor, "onetime_tasks", None)
    if isinstance(onetime_tasks, (list, tuple)):
        for index, task in enumerate(onetime_tasks):
            issues.extend(_task_control_issues(task, f"executor.onetime_tasks[{index}]"))
    if controller is not None:
        issues.extend(start_controller_contract_issues(controller))
    return issues
