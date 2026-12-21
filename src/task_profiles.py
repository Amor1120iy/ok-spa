"""Ordered task plans with cycles, a resource ledger and portable presets.

Checkpoints contain no task settings or account data.  Task settings are only
exported through an explicit whitelist and never include paths or secrets.
"""
import hashlib
import json
import os
import re
import time
from pathlib import Path
from tempfile import NamedTemporaryFile


TASKS = {"estate": "AutoEstateTask", "daily": "AutoDailyTask", "training": "AutoTrainingTask",
         "redvine": "AutoCardGameTask", "coffee": "AutoCoffeeTask"}
CYCLE_DEFAULTS = {"repeat": 1, "interval": 0, "cooldown": 0, "weekdays": []}
CYCLE_LIMITS = {"repeat": (1, 99), "interval": (0, 86400), "cooldown": (0, 86400)}
CYCLE_KEYS = {
    "repeat": "Profile Repeat",
    "interval": "Profile Interval (s)",
    "cooldown": "Profile Cooldown (s)",
    "weekdays": "Profile Weekdays",
}
EXPORT_FORMAT = "ok-spa-task-profiles"
EXPORT_VERSION = 1
_MISSING = object()


class ProfileError(RuntimeError):
    pass


def parse_plan(text):
    steps = tuple(part.strip() for part in str(text).split(","))
    if len(set(steps)) != len(steps) or any(step not in TASKS for step in steps):
        raise ProfileError("请使用已支持的任务名，且不要重复")
    if any(step in ("coffee", "redvine") for step in steps[:-1]):
        raise ProfileError("咖啡或卡牌只能放在方案末尾")
    return steps


def parse_weekdays(value):
    """Accept a comma-separated list of 1-7 (Monday-Sunday), or an empty value."""
    if isinstance(value, (list, tuple)):
        parts = [str(item).strip() for item in value]
    else:
        raw = str(value or "").strip()
        parts = [] if not raw else [part.strip() for part in raw.split(",")]
    if not parts:
        return ()
    if any(not re.fullmatch(r"[1-7]", part) for part in parts):
        raise ProfileError("执行日请使用 1–7（周一至周日），用英文逗号分隔")
    return tuple(sorted({int(part) for part in parts}))


def cycle_settings(values):
    """Validate cycle settings from a config dict or already-mapped dict."""
    source = {}
    for key, config_key in CYCLE_KEYS.items():
        if key in values:
            source[key] = values[key]
        elif config_key in values:
            source[key] = values[config_key]
        else:
            source[key] = CYCLE_DEFAULTS[key]
    out = {}
    for key, (low, high) in CYCLE_LIMITS.items():
        value = source[key]
        if type(value) is not int or not low <= value <= high:
            raise ProfileError(f"{key} 必须是 {low}–{high} 的整数")
        out[key] = value
    out["weekdays"] = list(parse_weekdays(source["weekdays"]))
    return out


def _signature(profile, steps, settings, cycles):
    payload = [profile, steps, settings]
    if cycles != CYCLE_DEFAULTS:
        payload.append(cycles)
    raw = json.dumps(payload, sort_keys=True, allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def save(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as f:
        json.dump(state, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def execute(path: Path, profile, steps, settings, action, ready, run_step, *,
            cycles=None, sleep=None, weekday=None, ledger=None, resource_for_step=None):
    """An interrupted step may have spent resources. Never replay it on resume."""
    cycles = cycle_settings(cycles or {})
    repeat = cycles["repeat"]
    total = len(steps) * repeat
    signature = _signature(profile, steps, settings, cycles)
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
            if old["plan"] != signature or old["next"] >= total:
                raise ProfileError("任务顺序或设置已变化，请恢复原方案")
            state = old
        elif action != "Start":
            raise ProfileError("方案已完成")
    elif action != "Start":
        raise ProfileError("没有可恢复的进度")

    if action == "Start" and cycles["weekdays"] and weekday is not None:
        if (int(weekday) + 1) not in cycles["weekdays"]:
            raise ProfileError("今天不在方案执行日，已跳过")

    if ledger is not None:
        snapshot = ledger.snapshot()
        if snapshot["corrupt"]:
            raise ProfileError("方案资源账本无法读取或已损坏，请人工核对")
        if snapshot["pending"] and not state["pending"]:
            # The checkpoint settled but the ledger did not, so only the
            # resource record is outstanding. Confirm and Skip may archive it
            # without replaying anything; nothing else may.
            if action != "Confirm and Skip":
                raise ProfileError("方案资源账本有待核记录，请先核对")
            try:
                ledger.skip()
            except Exception as exc:
                raise ProfileError(str(exc)) from exc
            return "已归档人工核对的资源记录，未执行新任务"

    if state["pending"]:
        if action != "Confirm and Skip":
            raise ProfileError("请核对上一步结果，再选择确认并跳过")
        if ledger is not None and ledger.snapshot()["pending"]:
            try:
                ledger.skip()
            except Exception as exc:
                raise ProfileError(str(exc)) from exc
        state["next"] += 1
        state.update(pending=False, done=state["next"] >= total)
        save(path, state)
        return "已跳过人工核对的步骤，未执行新任务"
    if action == "Confirm and Skip" or (action == "Start" and unfinished):
        raise ProfileError("存在进度时请选择继续，不能重放已完成步骤")
    if action not in ("Start", "Resume"):
        raise ProfileError("请选择开始或继续")
    wait = sleep or time.sleep
    for index in range(state["next"], total):
        step = steps[index % len(steps)]
        cycle = index // len(steps) + 1
        if not ready():
            raise ProfileError("请核对待核记录、连接和大世界画面后重试")
        state.update(pending=True, done=False)
        save(path, state)
        resources = ()
        if ledger is not None and resource_for_step is not None:
            resources = tuple(resource_for_step(step) or ())
            if resources:
                try:
                    ledger.begin(cycle, step, resources)
                except Exception as exc:
                    raise ProfileError(str(exc)) from exc
        if run_step(step) is not True:
            raise ProfileError(f"{step} 未确认完成，已暂停，请核对后再操作")
        if resources:
            try:
                ledger.settle()
            except Exception as exc:
                raise ProfileError(str(exc)) from exc
        state.update(next=index + 1, pending=False, done=index + 1 >= total)
        save(path, state)
        if index + 1 < total:
            delay = cycles["interval"] if (index + 1) % len(steps) == 0 else cycles["cooldown"]
            if delay:
                wait(delay)
    return "方案已完成"


def _portable_value(value):
    if isinstance(value, bool):
        return True
    if type(value) in (int, float):
        return True
    if isinstance(value, str):
        return len(value) <= 200 and "\\" not in value and "/" not in value
    if isinstance(value, (list, tuple)) and len(value) <= 64:
        return all(_portable_value(item) for item in value)
    return False


def _clean_value(value):
    if isinstance(value, (list, tuple)):
        return [_clean_value(item) for item in value]
    return value


def export_profiles(config, tasks=None):
    """Return a portable whitelist-only snapshot of profile and task settings."""
    plans = {}
    for key in ("Plan A", "Plan B"):
        text = str(config.get(key, ""))
        parse_plan(text)
        plans[key] = text
    cycles = cycle_settings(config)
    task_settings = {}
    for name, task in sorted((tasks or {}).items()):
        if name not in TASKS.values():
            continue
        defaults = dict(getattr(task, "default_config", {}) or {})
        values = dict(getattr(task, "config", {}) or {})
        portable = {}
        for key in sorted(defaults):
            if key.startswith("_") or key not in values:
                continue
            value = values[key]
            if _portable_value(value):
                portable[key] = _clean_value(value)
        if portable:
            task_settings[name] = portable
    selected = config.get("Selected Profile")
    return {
        "format": EXPORT_FORMAT,
        "version": EXPORT_VERSION,
        "selected": selected if selected in ("A", "B") else "A",
        "plans": plans,
        "cycles": cycles,
        "task_settings": task_settings,
    }


def export_profiles_text(config, tasks=None):
    return json.dumps(export_profiles(config, tasks), ensure_ascii=False, indent=2)


def _valid_task_value(default, value):
    if isinstance(default, bool):
        return isinstance(value, bool)
    if type(default) is int:
        return type(value) is int
    if type(default) is float:
        return type(value) in (int, float) and not isinstance(value, bool)
    if isinstance(default, str):
        return isinstance(value, str)
    if isinstance(default, (list, tuple)):
        return isinstance(value, list) and all(
            type(item) in (int, float, str, bool) for item in value)
    return False


def import_profiles_text(text, defaults_by_task, validator=None):
    """Validate a portable profile JSON and return atomic updates.

    ``defaults_by_task`` maps task class names to their default config dicts.
    ``validator(task_name, key, value)`` may return an error string.  Nothing
    is applied unless the whole document is valid.
    """
    try:
        data = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise ProfileError("方案文件不是有效的 JSON") from exc
    if not isinstance(data, dict):
        raise ProfileError("方案文件格式无效")
    if data.get("format") != EXPORT_FORMAT or data.get("version") != EXPORT_VERSION:
        raise ProfileError("方案文件版本或格式不受支持")
    plans = data.get("plans")
    if not isinstance(plans, dict) or set(plans) != {"Plan A", "Plan B"}:
        raise ProfileError("方案文件缺少 Plan A / Plan B")
    for text_plan in plans.values():
        if not isinstance(text_plan, str):
            raise ProfileError("方案顺序必须是文本")
        parse_plan(text_plan)
    cycles = cycle_settings(data.get("cycles") or {})
    selected = data.get("selected", "A")
    if selected not in ("A", "B"):
        raise ProfileError("选择的方案无效")
    raw_tasks = data.get("task_settings") or {}
    if not isinstance(raw_tasks, dict):
        raise ProfileError("任务设置格式无效")
    task_updates = {}
    for task_name, values in raw_tasks.items():
        if task_name not in TASKS.values() or task_name not in defaults_by_task:
            raise ProfileError(f"方案文件包含未知任务：{task_name}")
        if not isinstance(values, dict):
            raise ProfileError(f"{task_name} 的设置格式无效")
        defaults = defaults_by_task[task_name]
        checked = {}
        for key, value in values.items():
            if key.startswith("_") or key not in defaults:
                raise ProfileError(f"{task_name} 包含不允许导入的设置：{key}")
            if not _portable_value(value) or not _valid_task_value(defaults[key], value):
                raise ProfileError(f"{task_name} 的设置 {key} 类型或内容无效")
            if callable(validator):
                problem = validator(task_name, key, value)
                if problem:
                    raise ProfileError(f"{task_name} 的 {key} 无效：{problem}")
            checked[key] = _clean_value(value)
        task_updates[task_name] = checked
    profile = {
        "Plan A": plans["Plan A"],
        "Plan B": plans["Plan B"],
        "Selected Profile": selected,
        "Profile Repeat": cycles["repeat"],
        "Profile Interval (s)": cycles["interval"],
        "Profile Cooldown (s)": cycles["cooldown"],
        "Profile Weekdays": ",".join(str(day) for day in cycles["weekdays"]),
    }
    return {"profile": profile, "tasks": task_updates}
