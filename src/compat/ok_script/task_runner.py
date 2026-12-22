"""Run one task instance under the current one-time lifecycle.

ok-script 3.0.31 owns the one-time lifecycle inside
``ok.task.TaskExecutor.execute()`` (``ok/task/TaskExecutor.py:802-863``): it
takes the task from ``next_task()``, sets ``start_time`` / ``running`` /
``current_task``, emits ``communicate.task``, calls ``_prepare_task_for_run``
(which runs ``interaction.on_run()`` for a one-time task), calls ``run()`` and
finally ``disable()`` plus ``task_done``.

There is no public API to run *another* task instance under that lifecycle:

* ``TaskExecutor.submit()`` runs its callable on the executor thread *after*
  the current task finishes, so awaiting it from inside a running task
  deadlocks.
* ``enqueue_onetime_task()`` only appends to the scheduler queue; it runs after
  the task that is queued right now, which is the one asking.
* ``TaskExecutor.next_task()`` picks from ``onetime_tasks`` / ``trigger_tasks``
  and has no "run this task now" form.

A profile step therefore borrows the lifecycle of the task that is already
running: the profile task keeps ``current_task`` (so pause, stop and the
MCP guard keep checking it), while the step reuses its executor thread. The
two framework surfaces that are not public are collected here:

``app_of``
    ``BaseTask.__init__`` stores the app on the private ``_app`` attribute
    with no accessor. ``BaseTask.tr()`` needs it, so a child instance has to be
    built with the same app.

``prepare_foreground``
    ``TaskExecutor._prepare_task_for_run`` is private, but the only thing it
    does for a one-time task is call the public ``executor.interaction.on_run()``;
    that property is used directly so a step starts from a foreground window.

Everything else the step needs (``running``, ``config``, ``info``,
``check_enabled``) is a plain attribute or public method. Contract guards in
``tests/TestCompatTaskRunner.py`` fail if ok-script changes these surfaces.
"""

from __future__ import annotations


def app_of(task):
    """Return the ok-script app object bound to ``task``.

    ``BaseTask.__init__`` keeps it in ``_app`` (``ok/task/task.py:59-61``) and
    offers no public accessor. Returns ``None`` when the task was built without
    one, which is what the task tests do.
    """

    return getattr(task, "_app", None)


def prepare_foreground(executor) -> bool:
    """Bring the game window forward the way a one-time task run does.

    ``TaskExecutor._prepare_task_for_run`` (``ok/task/TaskExecutor.py:802-812``)
    calls ``interaction.on_run()`` before the first frame so foreground input
    backends such as Pynput can capture. Returns whether the call was possible.
    """

    interaction = getattr(executor, "interaction", None)
    on_run = getattr(interaction, "on_run", None)
    if not callable(on_run):
        return False
    on_run()
    return True
