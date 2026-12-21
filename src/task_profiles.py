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
        raise ProfileError("请使用已支持的任务名，且不要重复")
    if any(step in ("coffee", "redvine") for step in steps[:-1]):
        raise ProfileError("咖啡或卡牌只能放在方案末尾")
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
            raise ProfileError("无法读取进度，请人工核对") from exc
        if (not isinstance(old, dict) or type(old.get("pending")) is not bool
                or type(old.get("next")) is not int or old["next"] < 0
                or type(old.get("done")) is not bool or not isinstance(old.get("plan"), str)):
            raise ProfileError("进度损坏，请人工核对")
        if old["done"] and old["pending"]:
            raise ProfileError("进度冲突，请人工核对")
        if not old["done"]:
            unfinished = True
            if old["plan"] != signature or old["next"] >= len(steps):
                raise ProfileError("任务顺序或设置已变化，请恢复原方案")
            state = old
        elif action != "Start":
            raise ProfileError("方案已完成")
    elif action != "Start":
        raise ProfileError("没有可恢复的进度")

    if state["pending"]:
        if action != "Confirm and Skip":
            raise ProfileError("请核对上一步结果，再选择确认并跳过")
        state["next"] += 1
        state.update(pending=False, done=state["next"] == len(steps))
        save(path, state)
        return "已跳过人工核对的步骤，未执行新任务"
    if action == "Confirm and Skip" or (action == "Start" and unfinished):
        raise ProfileError("存在进度时请选择继续，不能重放已完成步骤")
    if action not in ("Start", "Resume"):
        raise ProfileError("请选择开始或继续")
    for index in range(state["next"], len(steps)):
        step = steps[index]
        if not ready():
            raise ProfileError("请核对待核记录、连接和大世界画面后重试")
        state.update(pending=True, done=False)
        save(path, state)
        if run_step(step) is not True:
            raise ProfileError(f"{step} 未确认完成，已暂停，请核对后再操作")
        state.update(next=index + 1, pending=False, done=index + 1 == len(steps))
        save(path, state)
    return "方案已完成"
