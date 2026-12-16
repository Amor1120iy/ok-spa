"""One-click daily routine built on the locally supported, fail-closed tasks.

Only City Estate is included: it can navigate from the HUD, verify its result
and return to the HUD.  Coffee and card game remain separate tasks because the
local adapters expect their gameplay screen to be open already.
"""
from datetime import datetime
from pathlib import Path
import time
import uuid

from ok import Logger

from src.daily import ModuleResult, build_report, report_filename, write_report
from src.diagnostic_log import record_diagnostic
from src.event_log import record_event
from src.tasks.AutoEstateTask import AutoEstateTask

logger = Logger.get_logger(__name__)

DAILY_REPORTS_DIR = Path("reports") / "daily"


class AutoDailyTask(AutoEstateTask):
    """Run the daily routine from the HUD and finish only after returning home."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "Daily Automation"
        self.description = (
            "One-click daily routine. Currently runs the fully navigable City Estate "
            "ordinary-income module, shares its fail-closed claim guard, and succeeds "
            "only after returning to the main screen with no unresolved claim. "
            "Foreground, Simplified Chinese UI and 16:9 only."
        )
        self._last_estate_run = None

    def _report(self, run):
        """Capture the estate result; the daily task publishes one final report."""
        self._last_estate_run = run
        return run.report()

    def _wall_now(self):
        return datetime.now().astimezone()

    def _reports_dir(self):
        return DAILY_REPORTS_DIR

    def _module_result(self, estate_ok):
        run = self._last_estate_run
        if run is None:
            # AutoEstateTask returns before creating a run only for a pending guard.
            guard_path = self._guard.path if self._guard is not None else "configs/estate-guard.json"
            return ModuleResult(
                module="city_estate",
                status="blocked",
                success=False,
                outcome="blocked_unverified_pending",
                guard_pending=True,
                report=(
                    "Blocked: a previous City Estate income click has not been verified. "
                    "No input was sent. Check the in-game balance, then delete "
                    f"{guard_path} to unlock."
                ),
            )

        guard_pending = bool(self._guard.pending())
        if not (run.succeeded and estate_ok):
            status = "failed"
        elif not run.home:
            status = "partial"
        elif guard_pending:
            status = "partial"
        else:
            status = "completed"

        notes = list(run.notes)
        if guard_pending and run.succeeded:
            notes.append(
                "The claim guard is still pending. The next daily run will be blocked "
                "until the balance is checked and the guard file is removed."
            )
        report = run.report()
        if guard_pending and run.succeeded:
            report += ("\nThe claim guard is still pending; the next daily run will be blocked "
                       "until the guard file is removed after a balance check.")
        return ModuleResult(
            module="city_estate",
            status=status,
            success=status == "completed",
            outcome=run.outcome or ("return_unconfirmed" if not run.home else "unknown"),
            returned_home=bool(run.home),
            claim_confirmed=bool(run.confirmed),
            guard_pending=guard_pending,
            notes=notes,
            report=report,
        )

    def run(self):
        started_at = self._wall_now()
        started_clock = time.monotonic()
        self._last_estate_run = None
        estate_ok = super().run()
        finished_at = self._wall_now()
        result = self._module_result(bool(estate_ok))
        run_id = uuid.uuid4().hex[:8]
        status = result.status
        message = f"Daily Automation · {status}\nCity Estate: {result.outcome}.\n{result.report}"
        report = build_report(
            run_id=run_id,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=time.monotonic() - started_clock,
            results=[result],
            message=message,
        )
        # aggregate_status and the module agree for this single-module release;
        # keep the task return value tied to the report, not just the estate click.
        success = bool(report["success"])
        self.info_set("Task Result", message)
        if success:
            self.log_info(message, notify=True)
        else:
            self.log_warning(message, notify=True)
        record_event(type(self).__name__, f"daily_{report['status']}")
        record_diagnostic(
            self, "task_outcome", outcome=report["status"], result=success,
            module_outcome=result.outcome or "unknown",
        )
        try:
            target = self._reports_dir() / report_filename(started_at, run_id)
            report["report_file"] = str(target)
            written = write_report(report, self._reports_dir(), filename=target.name)
            logger.info(f"Daily report saved: {written}")
        except (OSError, ValueError) as error:
            # Reporting must not turn an already-verified game action into a retry.
            self.log_warning(f"Daily report was not saved ({type(error).__name__}).", notify=False)
        return success
