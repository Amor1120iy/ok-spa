"""Fresh decision frames for the combat trigger tasks.

ok-script's trigger executor calls ``run()`` with the frame cached at the start
of its cycle.  Reusing that cache for a second decision - most importantly
right after a dodge/resolve prompt was answered - can turn one old screenshot
into two apparent confirmations.  These tasks therefore ask the executor for a
new capture each time they inspect the screen, through the public
``TaskExecutor.next_frame`` API.

ok-script 3.0.31 has no opt-in fresh capture per decision:
``TaskExecutor.execute()`` only calls ``next_frame(time_out=4)`` when the task
cycle advanced or no frame is cached (``ok/task/TaskExecutor.py:814-870``), so
later trigger tasks in the same cycle reuse that frame.  The ``frame``
property is the project-side adapter; upstream feature request drafted as U4
(not filed yet).  ``src/compat/ok_script/trigger_contract.py`` pins the 3.0.31
cache semantics with a contract check; when they change, the mixin logs the
mismatch and falls back to the cached ``executor.frame``.  Remove this override
once ok-script offers an opt-in fresh capture per decision.

Existing tests that replace ``frame`` with a PropertyMock keep working
unchanged; a failed capture returns ``None`` so the tasks follow their
existing no-frame / release-input paths.
"""
from __future__ import annotations

from src.compat.ok_script.trigger_contract import fresh_frame_supported


class FreshFrameMixin:
    """Expose ``frame`` as a newly captured frame with a bounded wait."""

    # Long enough for a healthy WGC request, short enough that a stalled or
    # disconnected capture cannot keep a combat input held until a 6 s timeout.
    decision_frame_timeout = 1.0

    @property
    def frame(self):
        executor = getattr(self, "executor", None)
        if executor is None:
            return None
        if not fresh_frame_supported():
            return executor.frame
        return executor.next_frame(time_out=self.decision_frame_timeout)
