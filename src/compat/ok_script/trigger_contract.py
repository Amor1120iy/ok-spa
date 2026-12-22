"""Contract guards for the ok-script 3.0.31 trigger lifecycle hooks ok-spa adapts.

Why this adapter exists
-----------------------
ok-script 3.0.31 exposes no public way to:

* enable a ``TriggerTask`` without bringing the game window to the foreground.
  ``BaseTask.enable()`` always calls ``executor.interaction.on_run()``
  (``ok/task/task.py:1237-1254``) and ``TriggerTask.enable()`` has no option or
  hook to skip it (``1462-1464``).  Turning on a background trigger switch
  would steal focus from whatever window the user is working in, so
  ``GameTriggerTask.enable()`` calls :func:`enable_trigger_task`, which
  reproduces the 3.0.31 enable flow without that single focus call.  Upstream
  feature request: "Allow enabling a TriggerTask without bringing the game
  window to the foreground" (drafted locally as U3, not filed yet).
* ask for a new capture at every trigger decision.  ``TaskExecutor.execute()``
  only calls ``next_frame(time_out=4)`` when the task cycle advanced or no
  frame is cached, so later trigger tasks in the same cycle - and a second
  screen inspection inside one ``run()`` - reuse that frame
  (``ok/task/TaskExecutor.py:815-870``).  ``src/tasks/fresh_frame.py``
  therefore reads ``executor.next_frame(time_out=1.0)`` for each decision.
  Upstream feature request: opt-in fresh capture per decision for trigger
  tasks (drafted locally as U4, not filed yet).

The checks below pin the 3.0.31 version, the signatures and the exact calls,
assignments, conditions and return values the adapted code relies on.  On
mismatch:

* :func:`enable_trigger_task` logs the mismatch and delegates to the stock
  ``TriggerTask.enable`` - enabling still works, but the window may be focused;
* :func:`fresh_frame_supported` logs the mismatch once and ``FreshFrameMixin``
  falls back to the cached ``executor.frame``.

Removal conditions: when ok-script offers a public option/hook to enable a
trigger task without the focus call, call ``TriggerTask.enable`` with it from
``GameTriggerTask.enable`` and delete :func:`enable_trigger_task`; when it
offers an opt-in fresh capture per decision, drop ``FreshFrameMixin.frame``
and :func:`fresh_frame_supported`.  Contract tests live in
``tests/TestTriggerContract.py``; ``tests/TestGameFocus.py`` and
``tests/TestMain.py`` cover the task behaviour.
"""
from __future__ import annotations

import ast
import inspect
import textwrap

from ok import Logger, communicate
from ok.task.TaskExecutor import TaskExecutor
from ok.task.task import BaseTask, TriggerTask

from src.compat.ok_script.executor_contract import (
    EXPECTED_OK_SCRIPT_VERSION,
    installed_ok_script_version,
)

logger = Logger.get_logger(__name__)

# Calls/assignments made by BaseTask.enable() (ok/task/task.py:1237-1254) and
# TriggerTask.enable()/disable()/on_create() (1462-1468, 1453-1454).  The
# adapter reproduces the happy path for a TriggerTask; the exclusive-owner
# branch in BaseTask.enable() never applies to a TriggerTask because it is
# guarded by ``not isinstance(self, TriggerTask)``.
_ENABLE_CALLS = (
    "self.info_clear",
    "self.ensure_capture",
    "self.executor.interaction.on_run",
    "self.executor.enqueue_onetime_task",
    "communicate.task.emit",
    "logger.info",
)
_ENABLE_ASSIGNMENTS = ("self._enabled = True",)
_TRIGGER_ENABLE_CALLS = ("super().enable",)
_TRIGGER_ENABLE_ASSIGNMENTS = ("self.config['_enabled'] = True",)
_TRIGGER_DISABLE_CALLS = ("super().disable",)
_TRIGGER_DISABLE_ASSIGNMENTS = ("self.config['_enabled'] = False",)
_TRIGGER_ON_CREATE_ASSIGNMENTS = ("self._enabled = self.config.get('_enabled', False)",)

# TaskExecutor.next_frame() (TaskExecutor.py:337-372) must start from a cleared
# cache, capture through the device method and store the new frame.
_NEXT_FRAME_CALLS = ("self.method.get_frame", "self.reset_scene", "self.check_enabled")
_NEXT_FRAME_ASSIGNMENTS = ("self._frame = frame", "self._last_frame = frame")
_NEXT_FRAME_CONDITIONS = ("time_out is not None and time.time() - start >= time_out",)
# TaskExecutor.execute() (TaskExecutor.py:814-870) reuses the cycle frame: the
# capture only happens when the cycle advanced or no frame is cached.
_EXECUTE_CALLS = ("self.next_frame", "task.run")
_EXECUTE_CONDITIONS = ("cycled or self._frame is None",)
_BASE_FRAME_RETURNS = ("self.executor.frame",)

# None until the first check; then whether the fresh-frame override may run.
_fresh_frame_state: bool | None = None


def reset_trigger_contract_cache() -> None:
    """Forget the cached fresh-frame contract result (tests and hot reloads)."""
    global _fresh_frame_state
    _fresh_frame_state = None


def _function_facts(func) -> dict:
    """Return signature, calls, assignments, conditions and returns of ``func``.

    Raises ``ValueError`` when the function signature or source cannot be
    inspected; callers turn that into a contract issue instead of crashing.
    """
    try:
        signature = str(inspect.signature(func))
    except (TypeError, ValueError) as error:
        raise ValueError(f"signature is unavailable ({error})") from error
    try:
        source = textwrap.dedent(inspect.getsource(func))
        tree = ast.parse(source)
    except (OSError, TypeError, SyntaxError) as error:
        raise ValueError(f"source is unavailable ({error})") from error
    facts = {
        "signature": signature,
        "calls": set(),
        "assignments": set(),
        "conditions": set(),
        "returns": set(),
    }
    for node in ast.walk(tree.body[0]):
        if isinstance(node, ast.Call):
            facts["calls"].add(ast.unparse(node.func))
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                facts["assignments"].add(
                    f"{ast.unparse(target)} = {ast.unparse(node.value)}"
                )
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            facts["assignments"].add(
                f"{ast.unparse(node.target)} = {ast.unparse(node.value)}"
            )
        elif isinstance(node, ast.AugAssign):
            facts["assignments"].add(
                f"{ast.unparse(node.target)} {type(node.op).__name__} "
                f"{ast.unparse(node.value)}"
            )
        elif isinstance(node, ast.If):
            facts["conditions"].add(ast.unparse(node.test))
        elif isinstance(node, ast.While):
            facts["conditions"].add(ast.unparse(node.test))
        elif isinstance(node, ast.Return) and node.value is not None:
            facts["returns"].add(ast.unparse(node.value))
    return facts


def _shape_issues(
    label,
    func,
    *,
    signature=None,
    calls=(),
    assignments=(),
    conditions=(),
    returns=(),
):
    try:
        facts = _function_facts(func)
    except ValueError as error:
        return [f"{label} {error}"]
    issues = []
    if signature is not None and facts["signature"] != signature:
        issues.append(
            f"{label} signature is {facts['signature']}; expected {signature}"
        )
    for call in calls:
        if call not in facts["calls"]:
            issues.append(f"{label} no longer calls {call}()")
    for assignment in assignments:
        if assignment not in facts["assignments"]:
            issues.append(f"{label} no longer assigns {assignment}")
    for condition in conditions:
        if condition not in facts["conditions"]:
            issues.append(f"{label} no longer tests {condition!r}")
    for value in returns:
        if value not in facts["returns"]:
            issues.append(f"{label} no longer returns {value}")
    return issues


def trigger_enable_contract_issues(*, version: str | None = None) -> list[str]:
    """Return what makes the copied non-focusing enable flow stale.

    A wrong ok-script version is reported alone: the member checks describe
    3.0.31 and would only add noise for another release.
    """
    actual_version = installed_ok_script_version() if version is None else version
    if actual_version != EXPECTED_OK_SCRIPT_VERSION:
        return [
            f"ok-script version is {actual_version!r}; "
            f"expected {EXPECTED_OK_SCRIPT_VERSION!r}"
        ]
    issues: list[str] = []
    if not issubclass(TriggerTask, BaseTask):
        issues.append("TriggerTask no longer subclasses BaseTask")
    if TriggerTask.enable is BaseTask.enable:
        issues.append("TriggerTask.enable is no longer a separate override")
    if not callable(getattr(getattr(communicate, "task", None), "emit", None)):
        issues.append("communicate.task.emit() is missing")
    issues.extend(
        _shape_issues(
            "BaseTask.enable",
            BaseTask.enable,
            signature="(self)",
            calls=_ENABLE_CALLS,
            assignments=_ENABLE_ASSIGNMENTS,
        )
    )
    issues.extend(
        _shape_issues(
            "TriggerTask.enable",
            TriggerTask.enable,
            signature="(self)",
            calls=_TRIGGER_ENABLE_CALLS,
            assignments=_TRIGGER_ENABLE_ASSIGNMENTS,
        )
    )
    issues.extend(
        _shape_issues(
            "TriggerTask.disable",
            TriggerTask.disable,
            signature="(self)",
            calls=_TRIGGER_DISABLE_CALLS,
            assignments=_TRIGGER_DISABLE_ASSIGNMENTS,
        )
    )
    issues.extend(
        _shape_issues(
            "TriggerTask.on_create",
            TriggerTask.on_create,
            signature="(self)",
            assignments=_TRIGGER_ON_CREATE_ASSIGNMENTS,
        )
    )
    issues.extend(
        _shape_issues(
            "BaseTask.info_clear", BaseTask.info_clear, signature="(self)"
        )
    )
    issues.extend(
        _shape_issues(
            "BaseTask.ensure_capture",
            BaseTask.ensure_capture,
            signature="(self, config=None)",
        )
    )
    issues.extend(
        _shape_issues(
            "TaskExecutor.enqueue_onetime_task",
            TaskExecutor.enqueue_onetime_task,
            signature="(self, task)",
        )
    )
    return issues


def fresh_frame_contract_issues(*, version: str | None = None) -> list[str]:
    """Return what invalidates the per-decision fresh-frame override."""
    actual_version = installed_ok_script_version() if version is None else version
    if actual_version != EXPECTED_OK_SCRIPT_VERSION:
        return [
            f"ok-script version is {actual_version!r}; "
            f"expected {EXPECTED_OK_SCRIPT_VERSION!r}"
        ]
    issues: list[str] = []
    issues.extend(
        _shape_issues(
            "TaskExecutor.next_frame",
            TaskExecutor.next_frame,
            signature="(self, time_out=6)",
            calls=_NEXT_FRAME_CALLS,
            assignments=_NEXT_FRAME_ASSIGNMENTS,
            conditions=_NEXT_FRAME_CONDITIONS,
        )
    )
    issues.extend(
        _shape_issues(
            "TaskExecutor.execute",
            TaskExecutor.execute,
            calls=_EXECUTE_CALLS,
            conditions=_EXECUTE_CONDITIONS,
        )
    )
    base_frame = inspect.getattr_static(BaseTask, "frame", None)
    if not isinstance(base_frame, property) or base_frame.fget is None:
        issues.append("BaseTask.frame is no longer a property")
    else:
        issues.extend(
            _shape_issues(
                "BaseTask.frame",
                base_frame.fget,
                signature="(self)",
                returns=_BASE_FRAME_RETURNS,
            )
        )
    executor_frame = inspect.getattr_static(TaskExecutor, "frame", None)
    if not isinstance(executor_frame, property) or executor_frame.fget is None:
        issues.append("TaskExecutor.frame is no longer a property")
    return issues


def enable_trigger_task(task) -> None:
    """Enable ``task`` like ``TriggerTask.enable()`` without focusing the game.

    The ok-script 3.0.31 happy path of ``BaseTask.enable()`` plus
    ``TriggerTask.enable()`` minus ``executor.interaction.on_run()``.  If the
    upstream flow drifted, log the contract issues and fall back to the stock
    ``TriggerTask.enable`` so the switch still works.
    """
    issues = trigger_enable_contract_issues()
    if issues:
        logger.error(
            "trigger-enable adapter contract mismatch, falling back to stock "
            f"TriggerTask.enable: {'; '.join(issues)}"
        )
        TriggerTask.enable(task)
        return
    if not task._enabled:
        task._enabled = True
        task.info_clear()
        task.ensure_capture()
        task.executor.enqueue_onetime_task(task)
        logger.info(f'enabled task {task}')
    communicate.task.emit(task)
    task.config['_enabled'] = True


def fresh_frame_supported() -> bool:
    """Whether ``FreshFrameMixin`` may request ``executor.next_frame`` per read."""
    global _fresh_frame_state
    if _fresh_frame_state is None:
        issues = fresh_frame_contract_issues()
        if issues:
            logger.error(
                "fresh-frame adapter contract mismatch, falling back to the "
                f"cached executor.frame: {'; '.join(issues)}"
            )
        _fresh_frame_state = not issues
    return _fresh_frame_state
