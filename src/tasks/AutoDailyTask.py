"""One-click daily routine with individually ordered, fail-closed steps.

The dedicated Daily Tasks page exposes each step's switch and a reorderable
plan. The task's original settings and run options stay unchanged. City Estate
retains its claim guard; reward and extra pages keep their separate
fail-closed runners. Adjacent steps handled by the same runner are sent in the
chosen order, and the first non-completed step stops the rest of the run.
"""
from datetime import datetime
from pathlib import Path
import time
import uuid

from ok import Logger

from src.action_gateway import ActionGateway
from src.action_journal import ActionJournal
from src.daily import ModuleResult, build_report, report_filename, write_report
from src.daily_extras import DailyExtrasRunner
from src.daily_plan import (
    DAILY_STEPS, DEFAULT_PLAN_ORDER, LEGACY_MASTER_KEY, ORDER_KEY,
    PROGRESS_CURRENT_KEY, PROGRESS_DONE_KEY, PROGRESS_TOTAL_KEY,
    STEP_CONFIG_KEYS, VERSION_KEY, enabled_steps, execution_groups,
    migrate_plan, step_state_key, validate_order,
)
from src.daily_rewards import (DEFAULT_DAILY_GUARD_PATH, DailyRewardsRunner,
                               TaskRewardsSession, report_text)
from src.diagnostic_log import record_diagnostic
from src.event_log import record_event
from src.task_icons import task_icon
from src.tasks.AutoEstateTask import AutoEstateTask

logger = Logger.get_logger(__name__)

DAILY_REPORTS_DIR = Path("reports") / "daily"


class AutoDailyTask(AutoEstateTask):
    """Run the daily routine from the HUD and finish only after returning home."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Kept registered as the runtime engine behind the dedicated Daily Tasks
        # page, but hidden from the manual task list so there is only one entry.
        self.visible = False
        self.icon = task_icon("daily")
        self.name = "Daily Automation"
        self.description = (
            "One-click daily routine with an independent switch for every step. Turn "
            "steps on or off and drag them into the order you want: City Estate ordinary "
            "income, 城中漫游 rewards, 侦探行令 rewards, 阶段计划 rewards, sign-in, and mailbox "
            "claim-all. Sign-in and mail are opt-in OCR steps. The first incomplete step "
            "stops later steps; every claim remains fail-closed and never buys levels, "
            "passes or bundles. Foreground, Simplified Chinese UI and 16:9 only."
        )
        self.default_config.update({
            step.config_key: step.default_enabled for step in DAILY_STEPS
        })
        self.default_config.update({
            LEGACY_MASTER_KEY: True,
            ORDER_KEY: list(DEFAULT_PLAN_ORDER),
            VERSION_KEY: 0,
        })
        self.config_description.update({
            "Claim Daily Rewards": "Legacy compatibility setting. It is applied only once "
                                   "during migration to carry an old off state into the "
                                   "individual step switches, then ignored. Use the six step "
                                   "switches on the Daily Tasks page.",
            "Claim Roam Rewards": "Claim free 城中漫游 rewards: completed task rows and "
                                  "red-dotted 20–100 activity tiers. Requires Read Only "
                                  "(No Claim) to be off.",
            "Claim Pass Rewards": "Claim the 侦探行令 纪事 and 行录 rewards only while the red "
                                  "dot is shown. Requires Read Only (No Claim) to be off; "
                                  "never buys levels or unlocks passes.",
            "Claim Stage Plan Rewards": "Claim red-dotted 阶段计划 stage rewards. Requires "
                                        "Read Only (No Claim) to be off.",
            "Claim Sign-in Rewards": "Opt-in OCR step: claim 开幕签到 only when exactly one "
                                      "待领取 card and its 领取 button are confirmed twice. "
                                      "Unknown layouts stop without input.",
            "Claim Mail Rewards": "Opt-in OCR step: use only the single visible 领取全部 / "
                                  "一键领取 button. Single attachments are left alone; never "
                                  "selects, deletes, or reads mail content.",
            "Daily Plan Order": "Ordered list of all daily step ids. Edit in the task's "
                                "dedicated Daily Tasks page.",
            "Daily Plan Version": "Internal version of the migrated daily plan settings.",
        })
        # Plan-internal fields stay hidden in task settings. The task itself is
        # kept in the executor for scheduling but is not shown as a manual card.
        self.config_type.update({
            key: {"hidden": True}
            for key in (
                LEGACY_MASTER_KEY, "Run City Estate Income", ORDER_KEY, VERSION_KEY,
            )
        })
        self._last_estate_run = None

    def validate_config(self, key, value):
        if key == ORDER_KEY:
            return validate_order(value)
        if key in {*STEP_CONFIG_KEYS, LEGACY_MASTER_KEY}:
            if not isinstance(value, bool):
                return f"{key} must be true or false."
            return None
        if key == VERSION_KEY:
            if isinstance(value, bool) or not isinstance(value, int):
                return f"{key} must be an integer."
            return None
        return super().validate_config(key, value)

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

    def _reward_sections(self):
        """Enabled reward sections, in the user's saved execution order."""
        return [step.id for step in enabled_steps(self.config)
                if step.group == "rewards"]

    def _extra_sections(self):
        """Enabled opt-in OCR steps, in the user's saved execution order."""
        return [step.id for step in enabled_steps(self.config)
                if step.group == "extras"]

    def _rewards_skip_reason(self, estate):
        if not self._reward_sections() and not self._extra_sections():
            return "No reward or extra steps are enabled in the daily plan."
        if bool(self.config.get("Read Only (No Claim)", True)):
            return "Daily rewards were skipped because Read Only (No Claim) is on."
        if estate is not None and (estate.status == "blocked" or estate.guard_pending):
            return "Daily rewards were skipped because City Estate has a pending claim guard."
        if estate is not None and not estate.returned_home:
            return "Daily rewards were skipped because City Estate did not confirm the main screen."
        return None

    def _run_rewards(self, sections=None):
        gateway = self._make_rewards_gateway()
        runner = DailyRewardsRunner(TaskRewardsSession(self),
                                    sections=list(self._reward_sections()
                                                  if sections is None else sections),
                                    gateway=gateway, report_unselected=False)
        report = runner.run()
        guard_pending = bool(getattr(report, "guard_pending", False))
        if guard_pending:
            status = "blocked"
        else:
            status = "failed" if report.outcome in ("failed", "stopped") else report.outcome
        summary = "; ".join(f"{name}={value}" for name, value in report.sections.items()) or "none"
        return ModuleResult(
            module="daily_rewards",
            status=status,
            success=status == "completed",
            outcome=summary,
            returned_home=bool(report.returned_home),
            claim_confirmed=bool(report.claim_confirmed),
            guard_pending=guard_pending,
            notes=list(report.notes),
            report=report_text(report),
        )

    def _run_extras(self, sections=None):
        gateway = self._make_rewards_gateway()
        runner = DailyExtrasRunner(TaskRewardsSession(self),
                                   sections=list(self._extra_sections()
                                                 if sections is None else sections),
                                   gateway=gateway, report_unselected=False)
        report = runner.run()
        guard_pending = bool(getattr(report, "guard_pending", False))
        if guard_pending:
            status = "blocked"
        else:
            status = "failed" if report.outcome in ("failed", "stopped") else report.outcome
        summary = "; ".join(f"{name}={value}" for name, value in report.sections.items()) or "none"
        return ModuleResult(
            module="daily_extras",
            status=status,
            success=status == "completed",
            outcome=summary,
            returned_home=bool(report.returned_home),
            claim_confirmed=bool(report.claim_confirmed),
            guard_pending=guard_pending,
            notes=list(report.notes),
            report=report_text(report),
        )

    def _rewards_guard_path(self):
        guard = getattr(self, "_guard", None)
        if guard is not None:
            return guard.path.parent / "daily-guard.json"
        return DEFAULT_DAILY_GUARD_PATH

    def _runtime_guard_check(self):
        """Shared read-only input guard (stop / foreground / keys held)."""
        from src.input_guard import GuardDecision
        probe = getattr(type(self), "_input_guard_check", None)
        if probe is None:
            return GuardDecision.allow()
        return probe(self)

    def _make_rewards_gateway(self):
        return ActionGateway(ActionJournal(self._rewards_guard_path()),
                             runtime_check=self._runtime_guard_check)

    def _run_plan_group(self, kind, members):
        """Run one adjacent group without retrying or swallowing its failure."""
        if kind == "estate":
            self._last_estate_run = None
            estate_ok = super().run()
            return self._module_result(bool(estate_ok))
        if kind == "rewards":
            return self._run_rewards(members)
        return self._run_extras(members)

    def _publish_plan_step(self, step_id, state):
        self.info_set(step_state_key(step_id), state)

    def _publish_plan_group(self, members, state):
        for step_id in members:
            self._publish_plan_step(step_id, state)

    def run(self):
        started_at = self._wall_now()
        started_clock = time.monotonic()
        self._last_estate_run = None
        migrate_plan(self.config)
        steps = enabled_steps(self.config)
        groups = execution_groups(steps)
        enabled_ids = {step.id for step in steps}
        disabled_ids = [step.id for step in DAILY_STEPS if step.id not in enabled_ids]
        read_only = bool(self.config.get("Read Only (No Claim)", True))
        read_only_skips = []
        skip_messages = []
        results = []
        completed_steps = 0
        active_total = sum(
            len(members) for kind, members in groups
            if not (kind != "estate" and read_only)
        )
        for step in DAILY_STEPS:
            self._publish_plan_step(
                step.id, "pending" if step.id in enabled_ids else "off",
            )
        self.info_set(PROGRESS_DONE_KEY, 0)
        self.info_set(PROGRESS_TOTAL_KEY, active_total)
        self.info_set(PROGRESS_CURRENT_KEY, "")
        for index, (kind, members) in enumerate(groups):
            if kind != "estate" and read_only:
                # Read-only still allows the estate balance inspection, but no
                # claim page is opened.  Explicitly name the skipped switches.
                read_only_skips.extend(members)
                self._publish_plan_group(members, "skipped")
                continue
            self._publish_plan_group(members, "running")
            self.info_set(PROGRESS_CURRENT_KEY, ",".join(members))
            module = {"estate": "city_estate", "rewards": "daily_rewards",
                      "extras": "daily_extras"}[kind]
            label = {"estate": "City Estate", "rewards": "Daily rewards",
                     "extras": "Daily extras"}[kind]
            try:
                result = self._run_plan_group(kind, members)
            except Exception as error:  # runners fail closed; never retry
                logger.exception(error)
                result = ModuleResult(
                    module=module,
                    status="failed",
                    success=False,
                    outcome="error",
                    report=(f"{label} stopped after {type(error).__name__}. "
                            "No retry was made."),
                )
            results.append(result)
            succeeded = result.status == "completed"
            self._publish_plan_group(
                members, "completed" if succeeded else result.status,
            )
            if succeeded:
                completed_steps += len(members)
                self.info_set(PROGRESS_DONE_KEY, completed_steps)
            if result.status != "completed":
                remaining = [
                    step_id
                    for _, later_members in groups[index + 1:]
                    for step_id in later_members
                ]
                for _, later_members in groups[index + 1:]:
                    self._publish_plan_group(later_members, "skipped")
                if remaining:
                    skip_messages.append(
                        f"Skipped remaining daily steps after {label} ended as "
                        f"{result.status}: {', '.join(remaining)}."
                    )
                break
        self.info_set(PROGRESS_CURRENT_KEY, "")

        finished_at = self._wall_now()
        run_id = uuid.uuid4().hex[:8]
        parts = [f"Daily Automation · {{status}}"]
        for result in results:
            if result.module == "city_estate":
                parts.append(f"City Estate: {result.outcome}.")
            parts.append(result.report or f"{result.module}: {result.outcome}.")
        if disabled_ids:
            parts.append(f"Disabled daily steps: {', '.join(disabled_ids)}.")
        if not results and not read_only_skips:
            parts.append("All daily steps are disabled in the daily plan.")
        if read_only_skips:
            parts.append(
                "Daily rewards were skipped because Read Only (No Claim) is on. "
                f"Skipped steps: {', '.join(read_only_skips)}."
            )
        parts.extend(skip_messages)
        report = build_report(
            run_id=run_id,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=time.monotonic() - started_clock,
            results=results,
            message="\n".join(parts),
        )
        status = report["status"]
        message = f"Daily Automation · {status}\n" + "\n".join(parts[1:])
        report["message"] = message
        # Keep the task return value tied to the aggregate report, not just one click.
        success = bool(report["success"])
        self.info_set("Task Result", message)
        if success:
            self.log_info(message, notify=True)
        else:
            self.log_warning(message, notify=True)
        record_event(type(self).__name__, f"daily_{report['status']}")
        record_diagnostic(
            self, "task_outcome", outcome=report["status"], result=success,
            module_outcome="; ".join(
                f"{item.module}:{item.outcome or 'unknown'}" for item in results
            ),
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
