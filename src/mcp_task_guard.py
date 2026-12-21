"""Keep MCP usable alongside trigger automation without cancelling one-time tasks.

ok-script's executor gives MCP runs exclusive ownership so their probes do not
race with game input.  Acquiring that ownership disables enabled one-time tasks
and temporarily pauses trigger tasks; trigger tasks keep their enabled setting
and resume after the MCP run releases the executor.

This project must not cancel a user-started one-time task just because a
developer connected MCP, so reject a new MCP run while a one-time task is
enabled or running, before it can stop that task.  Trigger tasks such as
automatic combat must not block MCP access: let the framework pause them for
the duration of the exclusive run and resume them afterwards.  Also skip the
normal foreground preparation inside MCP jobs: reading/probing the UI must
never bring the game window to the front.

The installed ok-script version is pinned by the project, and the regression
tests exercise this against its real TaskExecutor acquisition path.

Why this adapter exists (ok-script 3.0.31)
------------------------------------------
``TaskExecutor.acquire_exclusive(owner)`` is the only public entry point for
exclusive MCP ownership, but it always disables enabled one-time tasks and
cancels other owners' jobs, and it offers no option to refuse instead.  There
is no public API to inspect or trim ``_job_queue``, cancel the running job
through ``_cancel_requested``, wake the executor loop, or mark a job as
"do not bring the game to the foreground" in ``_prepare_task_for_run``.
``src/mcp_task_guard.py`` therefore wraps those three methods and reads/writes
the executor's queue/ownership state directly; the public ``exclusive_owner``,
``current_job``, ``onetime_tasks`` and ``lock`` members are used where they
exist.  ``mcp_task_guard_contract_issues`` validates the wrapped surface before
installation and the wrapper refuses an executor instance that lacks the state
with a logged ``RuntimeError`` instead of an ``AttributeError``.  The upstream
request is recorded in ``reports/issue_drafts/upstream/u8-mcp-exclusive-keep-onetime.md``
(local draft, not yet filed).  Removal condition: once ok-script offers an
option to keep one-time tasks when MCP acquires exclusivity, a public job-queue
cancellation API and a per-job "observer, do not prepare foreground" flag,
delete this module's wrappers and call the public API.
"""

from __future__ import annotations

import inspect

from ok import Logger

from src.combat_input import combat_input
from src.held_inputs import release_held_inputs
from src.mcp_context import MCP_PREFIX, is_mcp_execution

logger = Logger.get_logger(__name__)

_GUARD_MARKER = "_ok_spa_guards_active_automation"
_RELEASE_MARKER = "_ok_spa_releases_mcp_combat_input"
_PREPARE_MARKER = "_ok_spa_mcp_does_not_focus_game"
_COMBAT_HOLD_ATTR = "_ok_spa_mcp_combat_hold"
_BUSY_REASON = "an active one-time task; turn it off before using MCP"
_GUARDED_METHODS = (
    "acquire_exclusive",
    "release_exclusive",
    "_prepare_task_for_run",
    "_wake_executor",
)
_METHOD_SOURCE_TOKENS = {
    "acquire_exclusive": (
        "self._exclusive_owner",
        "self._job_queue",
        "job.future.cancel()",
        "job._cancel_requested.set()",
        "self._wake_executor()",
        "communicate.executor_exclusive.emit",
    ),
    "release_exclusive": (
        "self._exclusive_owner",
        "self._job_queue",
        "job.future.cancel()",
        "job._cancel_requested.set()",
        "self._wake_executor()",
        "communicate.executor_exclusive.emit",
    ),
    "_prepare_task_for_run": ("self.interaction.on_run()",),
}
_INIT_SOURCE_TOKENS = (
    "self._exclusive_owner = None",
    "self._job_queue = []",
    "self.current_job = None",
    "self.lock = threading.Lock()",
)
_JOB_SOURCE_TOKENS = (
    "self.future = Future()",
    "self._cancel_requested = threading.Event()",
)
_INSTANCE_STATE = (
    "lock",
    "_exclusive_owner",
    "_job_queue",
    "current_job",
    "onetime_tasks",
    "_wake_executor",
)


def _source_issues(subject, label, tokens):
    try:
        source = inspect.getsource(subject)
    except (OSError, TypeError) as exc:
        return [f"{label} source is unavailable to verify ({exc})"]
    missing = [token for token in tokens if token not in source]
    if missing:
        return [
            f"{label} no longer matches the 3.0.31 contract "
            f"(missing {', '.join(missing)})"
        ]
    return []


def mcp_task_guard_contract_issues(executor_cls=None):
    """Return what is missing from the ok-script 3.0.31 surface this guard wraps.

    The checks cover the three wrapped methods, the queue/ownership state they
    read and write, the executor's wake hook and the job cancellation flag.
    An empty list means ``install_mcp_task_guard`` may patch the class.
    """
    from src.compat.ok_script.executor_contract import (
        EXPECTED_OK_SCRIPT_VERSION,
        installed_ok_script_version,
    )

    version = installed_ok_script_version()
    if version != EXPECTED_OK_SCRIPT_VERSION:
        return [
            f"ok-script version is {version!r}, "
            f"expected {EXPECTED_OK_SCRIPT_VERSION!r}"
        ]
    try:
        from ok.task.TaskExecutor import ExecutorJob, TaskExecutor, communicate
    except Exception as exc:  # a broken install must fail closed, not crash
        return [f"ok.task.TaskExecutor could not be imported ({exc})"]
    if executor_cls is None:
        executor_cls = TaskExecutor

    issues = []
    for name in _GUARDED_METHODS:
        method = getattr(executor_cls, name, None)
        if not callable(method):
            issues.append(f"TaskExecutor.{name} is missing")
            continue
        tokens = _METHOD_SOURCE_TOKENS.get(name)
        if tokens:
            issues.extend(
                _source_issues(method, f"TaskExecutor.{name}", tokens)
            )
    init = getattr(executor_cls, "__init__", None)
    if not callable(init):
        issues.append("TaskExecutor.__init__ is missing")
    else:
        issues.extend(
            _source_issues(init, "TaskExecutor.__init__", _INIT_SOURCE_TOKENS)
        )
    job_init = getattr(ExecutorJob, "__init__", None)
    if not callable(job_init):
        issues.append("ExecutorJob.__init__ is missing")
    else:
        issues.extend(
            _source_issues(job_init, "ExecutorJob.__init__", _JOB_SOURCE_TOKENS)
        )
    if not hasattr(communicate, "executor_exclusive"):
        issues.append("communicate.executor_exclusive is missing")
    return issues


def _executor_instance_issues(executor):
    """Return missing runtime state on ``executor`` before the guard touches it."""
    issues = []
    for name in _INSTANCE_STATE:
        if not hasattr(executor, name):
            issues.append(f"executor.{name} is missing")
    wake = getattr(executor, "_wake_executor", None)
    if wake is not None and not callable(wake):
        issues.append("executor._wake_executor() is not callable")
    lock = getattr(executor, "lock", None)
    if lock is not None and not hasattr(lock, "__enter__"):
        issues.append("executor.lock is not a context manager")
    return issues


def _has_active_one_time_task(executor):
    return any(
        getattr(task, "enabled", False) or getattr(task, "running", False)
        for task in executor.onetime_tasks
    )


def _release_combat_hold(executor, owner):
    """Release the combat-input hold acquired for ``owner``, if still present."""
    hold = getattr(executor, _COMBAT_HOLD_ATTR, None)
    if hold is None or hold[0] != owner:
        return False
    try:
        hold[1].__exit__(None, None, None)
    finally:
        try:
            delattr(executor, _COMBAT_HOLD_ATTR)
        except AttributeError:
            pass
    return True


def install_mcp_task_guard():
    """Make MCP yield only to active one-time tasks and avoid focus; idempotent.

    Returns ``True`` when the guard is installed (or was already installed) and
    ``False`` when the installed ok-script no longer matches the 3.0.31
    contract; in the latter case the reason is logged and nothing is patched.
    """
    from ok.task.TaskExecutor import TaskExecutor, communicate
    from ok.task.exceptions import ExecutorBusyException

    original = TaskExecutor.acquire_exclusive
    if getattr(original, _GUARD_MARKER, False):
        return True
    issues = mcp_task_guard_contract_issues(TaskExecutor)
    if issues:
        logger.error(
            "MCP task guard not installed: unsupported ok-script TaskExecutor "
            f"surface: {'; '.join(issues)}"
        )
        return False

    def acquire_exclusive(executor, owner):
        if owner is None:
            raise ValueError("owner is required")
        if not isinstance(owner, str) or not owner.startswith(MCP_PREFIX):
            return original(executor, owner)
        issues = _executor_instance_issues(executor)
        if issues:
            message = (
                "unsupported ok-script TaskExecutor instance: "
                + "; ".join(issues)
            )
            logger.error(f"MCP task guard refused: {message}")
            raise RuntimeError(message)

        # Keep the check and ownership transition atomic with respect to the
        # executor itself.  MCP's TaskRunner acquires ownership *before* it
        # submits the job that would run a probe.
        with executor.lock:
            if executor._exclusive_owner == owner:
                return False
            if executor._exclusive_owner is not None:
                raise ExecutorBusyException(executor._exclusive_owner)
            if _has_active_one_time_task(executor):
                logger.warning("refused MCP execution while a one-time task is active")
                raise ExecutorBusyException(_BUSY_REASON)
            # Pausing the trigger loop alone does not release the left button
            # which AutoBattle keeps held between short trigger cycles.  Take
            # the combat-input ownership before publishing the exclusive
            # owner: this serializes with AutoBattle's held-attack decision
            # and makes every trigger yield until the MCP run is released.
            hold = combat_input.exclusive_input(owner)
            hold.__enter__()
            stale_jobs = [
                job for job in executor._job_queue if job.owner != owner
            ]
            owned_jobs = [
                job for job in executor._job_queue if job.owner == owner
            ]
            try:
                executor._job_queue = owned_jobs
                setattr(executor, _COMBAT_HOLD_ATTR, (owner, hold))
                executor._exclusive_owner = owner
            except BaseException:
                executor._job_queue = stale_jobs + owned_jobs
                if getattr(executor, "_exclusive_owner", None) == owner:
                    executor._exclusive_owner = None
                try:
                    delattr(executor, _COMBAT_HOLD_ATTR)
                except AttributeError:
                    pass
                hold.__exit__(None, None, None)
                raise

        # Also release any other sustained trigger input (for example story
        # skip keys), and let pause listeners reset their logical hold state.
        release_held_inputs(executor)
        logger.info(f"executor held exclusively by {owner}")
        for job in stale_jobs:
            job.future.cancel()
        job = executor.current_job
        if job is not None and job.owner != owner:
            job._cancel_requested.set()
        executor._wake_executor()
        communicate.executor_exclusive.emit(owner)
        return True

    setattr(acquire_exclusive, _GUARD_MARKER, True)
    TaskExecutor.acquire_exclusive = acquire_exclusive

    original_release = TaskExecutor.release_exclusive
    if not getattr(original_release, _RELEASE_MARKER, False):
        def release_exclusive(executor, owner):
            # Clear trigger-input ownership while the executor is still held,
            # so no trigger can press a key in the gap before framework
            # release wakes the trigger loop again.
            if getattr(executor, "_exclusive_owner", None) == owner:
                _release_combat_hold(executor, owner)
            return original_release(executor, owner)

        setattr(release_exclusive, _RELEASE_MARKER, True)
        TaskExecutor.release_exclusive = release_exclusive

    original_prepare = TaskExecutor._prepare_task_for_run
    if not getattr(original_prepare, _PREPARE_MARKER, False):
        def _prepare_task_for_run(executor, is_trigger_task):
            if not is_trigger_task and is_mcp_execution(executor):
                # Pynput/PyDirect's interaction.on_run() brings the game window
                # to the foreground.  MCP screenshots and code probes are
                # observers; only an explicit user/task action may change focus.
                return None
            return original_prepare(executor, is_trigger_task)

        setattr(_prepare_task_for_run, _PREPARE_MARKER, True)
        TaskExecutor._prepare_task_for_run = _prepare_task_for_run

    logger.info("installed MCP isolation from active automation and focus changes")
    return True
