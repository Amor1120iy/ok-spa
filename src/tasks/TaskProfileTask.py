"""Run snapshots of the selected task settings on the existing executor thread."""
from copy import deepcopy

from src.compat.ok_script.task_runner import app_of, prepare_foreground
from src.daily_rewards import TaskRewardsSession
from src.daily_rewards_reader import RewardsReader, gray, normalize_frame
from src.pending_charges import default_ledger
from src.task_icons import task_icon
from src.task_profiles import TASKS, ProfileError, execute, parse_plan
from src.tasks.MyBaseTask import MyBaseTask
from src.tasks.foreground import ForegroundGuard


class TaskProfileTask(ForegroundGuard, MyBaseTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "Task Profiles"
        self.description = "Experimental. Enter task names separated by commas. Check interrupted steps before skipping."
        self.icon = task_icon("daily")
        self.default_config.update({"Selected Profile": "A", "Plan A": "estate,daily",
                                    "Plan B": "training,redvine", "Profile Action": "Off"})
        self.config_type.update({
            "Selected Profile": {"options": ["A", "B"]},
            "Profile Action": {"options": ["Off", "Start", "Resume", "Confirm and Skip"]},
        })
        for key in ("Plan A", "Plan B"):
            self.config_description[key] = "Use estate, daily, training, redvine or coffee. Put redvine or coffee last."

    def validate_config(self, key, value):
        if key in ("Plan A", "Plan B"):
            try:
                parse_plan(value)
            except ProfileError as exc:
                return str(exc)
        if key in self.config_type and value not in self.config_type[key]["options"]:
            return "Invalid profile option."

    def run(self):
        try:
            message = self._run_plan()
        except (ProfileError, OSError, ValueError) as exc:
            self.info_set("Task Result", str(exc))
            return False
        self.info_set("Task Result", message)
        return True

    def _run_plan(self):
        profile = self.config.get("Selected Profile")
        action = self.config.get("Profile Action")
        if profile not in ("A", "B") or action not in ("Start", "Resume", "Confirm and Skip"):
            raise ProfileError("Choose a profile and an action first.")
        steps = parse_plan(self.config.get("Plan " + profile))
        registered = {type(task).__name__: task for task in self.executor.onetime_tasks}
        selected = {}
        for step in steps:
            task = registered.get(TASKS[step])
            if not task or task.enabled or task.running:
                raise ProfileError(f"{step} is unavailable or already running.")
            selected[step] = task
        settings = {name: deepcopy(dict(task.config)) for name, task in selected.items()}
        ledger = default_ledger()
        reader = RewardsReader()
        session = TaskRewardsSession(self)
        method = self.executor.method

        def ready():
            if ledger.snapshot().blocked:
                return False
            for _ in range(2):
                if session.stopped() or not session.foreground() or not session.input_ready()[0]:
                    return False
                image = normalize_frame(session.capture())
                if image is None or self.executor.method is not method or not reader.world(gray(image)):
                    return False
                session.sleep(.2)
            return not session.stopped() and self.executor.method is method

        def run_step(step):
            parent = self
            original = selected[step]
            if original.enabled or original.running:
                return False

            # Do not enable/enqueue or change the live task. The executor keeps
            # this profile as its current task, including pause and stop checks.
            class Step(type(original)):
                @property
                def enabled(self):
                    return parent.enabled and parent.executor.method is method

            child = Step(self.executor, app_of(self))
            child.config = deepcopy(settings[step])
            child.info = self.info
            self.info_set("Task Result", f"{profile} · {step}")
            if not child.enabled:
                return False
            # A one-time run brings the window forward before its first frame
            # (TaskExecutor._prepare_task_for_run); the step must do the same or
            # a window lost between two steps makes ready() fail the plan.
            prepare_foreground(self.executor)
            return child.run()

        path = ledger.path.parent / f"profile-{profile}.json"
        return execute(path, profile, steps, settings, action, ready, run_step)
