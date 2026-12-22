"""Ordered task plans. Checkpoints contain no task settings or account data."""
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


TASKS = {"estate": "AutoEstateTask", "daily": "AutoDailyTask", "training": "AutoTrainingTask",
         "redvine": "AutoCardGameTask", "coffee": "AutoCoffeeTask"}


class ProfileError(RuntimeError):
    pass


def parse_plan(text):
    steps = tuple(part.strip() for part in str(text).split(","))
    if len(set(steps)) != len(steps) or any(step not in TASKS for step in steps):
        raise ProfileError("Use supported task names only, without duplicates.")
    if any(step in ("coffee", "redvine") for step in steps[:-1]):
        raise ProfileError("Coffee or Card Game must be the last step.")
    return steps


def save(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as f:
        json.dump(state, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def execute(path: Path, profile, steps, settings, action, ready, run_step):
    """An interrupted step may have spent resources. Never replay it on resume."""
    raw = json.dumps([profile, steps, settings], sort_keys=True, allow_nan=False)
    signature = hashlib.sha256(raw.encode()).hexdigest()
    state = {"plan": signature, "next": 0, "pending": False, "done": False}
    unfinished = False
    if path.exists():
        try:
            old = json.loads(path.read_text("utf-8"))
        except (ValueError, OSError) as exc:
            raise ProfileError("The saved progress cannot be read; check it by hand.") from exc
        if (not isinstance(old, dict) or type(old.get("pending")) is not bool
                or type(old.get("next")) is not int or old["next"] < 0
                or type(old.get("done")) is not bool or not isinstance(old.get("plan"), str)):
            raise ProfileError("The saved progress is corrupt; check it by hand.")
        if old["done"] and old["pending"]:
            raise ProfileError("The saved progress conflicts with the plan; check it by hand.")
        if not old["done"]:
            unfinished = True
            if old["plan"] != signature or old["next"] >= len(steps):
                raise ProfileError("The task order or settings changed; restore the original plan.")
            state = old
        elif action != "Start":
            raise ProfileError("The plan is already complete.")
    elif action != "Start":
        raise ProfileError("There is no saved progress to resume.")

    if state["pending"]:
        if action != "Confirm and Skip":
            raise ProfileError("Check the previous step result first, then choose Confirm and Skip.")
        state["next"] += 1
        state.update(pending=False, done=state["next"] == len(steps))
        save(path, state)
        return "Skipped a step that needed a human check; nothing new was run."
    if action == "Confirm and Skip" or (action == "Start" and unfinished):
        raise ProfileError("Progress exists: resume instead of replaying finished steps.")
    if action not in ("Start", "Resume"):
        raise ProfileError("Choose Start or Resume.")
    for index in range(state["next"], len(steps)):
        step = steps[index]
        if not ready():
            raise ProfileError("Check the pending charges, the connection and the open world, then retry.")
        state.update(pending=True, done=False)
        save(path, state)
        if run_step(step) is not True:
            raise ProfileError(f"{step} was not confirmed finished; paused for you to check it.")
        state.update(next=index + 1, pending=False, done=index + 1 == len(steps))
        save(path, state)
    return "The plan is complete."
