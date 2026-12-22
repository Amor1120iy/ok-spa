"""Cultivation-material goals planned across training dungeons (opt-in).

Goal mode is a planner, not a second runner.  It turns a list of
``material -> target`` goals plus an inventory snapshot into the very same
:class:`src.training_queue.QueueItem` entries the ordered training queue
already runs, so every existing guarantee stays in place: the durable
pending-claim ledger, receipt verification, the stamina reserve and the stop on
lost focus or a manual stop.  Nothing here buys stamina, uses recovery items,
picks a team or sends input.

Two inputs are deliberately explicit rather than inferred:

* the **inventory snapshot** comes from :mod:`src.training_inventory`, which
  only parses counts.  A snapshot that is not confident blocks planning
  instead of being treated as "owned: 0".
* the **weekly remaining count** must be known before a weekly dungeon is
  planned.  The two weekly dungeons share three clears per week, so an unknown
  count never plans a weekly run (acceptance criterion of #25).

Drop data lives in ``src/training_catalogue.json`` next to this module and is
maintained offline.  Only dungeon categories and stamina costs are taken from
:mod:`src.training_reader`; drop quantities ship empty on purpose so nobody
mistakes placeholder numbers for verified data.
"""
from dataclasses import dataclass
import json
from pathlib import Path

from src.training_queue import QUEUE_MAX_ITEMS, QUEUE_MAX_ROUNDS, QUEUE_MIN_ROUNDS, QueueItem
from src.training_reader import (TRAINING_GROUPS, TRAINING_DUNGEON_OPTIONS, training_group,
                                 training_unit)
from src import training_inventory

TRAINING_GOAL_MODE = "Training Goal Mode"
TRAINING_GOALS = "Training Goals"
TRAINING_INVENTORY = "Training Inventory Snapshot"
TRAINING_WEEKLY_REMAINING = "Training Weekly Remaining"
GOAL_KEYS = (
    TRAINING_GOAL_MODE, TRAINING_GOALS, TRAINING_INVENTORY, TRAINING_WEEKLY_REMAINING,
)
GOAL_MAX_GOALS = 12
GOAL_MIN_TARGET = 1
GOAL_MAX_TARGET = 9999
WEEKLY_SHARED_CLEARS = 3
CATALOGUE_VERSION = 1
DEFAULT_CATALOGUE = Path(__file__).with_name("training_catalogue.json")
WEEKLY_CATEGORY = "重案回顾"
# Weekly dungeons reuse the party flow the queue never enters on its own, but a
# goal may still pin one explicitly: it is then planned only after the shared
# weekly clear count is known.
PINNABLE_DUNGEONS = TRAINING_DUNGEON_OPTIONS + tuple(TRAINING_GROUPS[WEEKLY_CATEGORY])

GOAL_MODE_HELP = (
    "Estimate ordinary runs from material gaps. Auto uses single claims in goal mode. Weekly "
    "runs are preview only. Recheck the inventory before each run. The queue enforces the "
    "reserve, receipt verification and pending charges."
)
GOALS_HELP = (
    "Enter one material=amount per line. Append @dungeon to pin a dungeon. Use at most 12 "
    "distinct materials. Blank lines and lines starting with # are ignored."
)
INVENTORY_HELP = (
    "Enter one material=amount per line, including zero counts. A blank snapshot in standalone "
    "training only scans the open bag. Review counts manually before running. Daily training "
    "needs a snapshot."
)
WEEKLY_HELP = (
    "Remaining clears for the two weekly dungeons this week, 0–3. Leave it empty when you have "
    "not checked the weekly page: goal mode then plans no weekly dungeon at all."
)

TRAINING_GOAL_DEFAULTS = {
    TRAINING_GOAL_MODE: False,
    TRAINING_GOALS: "",
    TRAINING_INVENTORY: "",
    TRAINING_WEEKLY_REMAINING: "",
}


def _note(zh, en):
    """Return one planner note as a (Chinese, English) pair."""
    return (zh, en)


def notes_zh(plan):
    return tuple(zh for zh, _ in plan.notes)


def notes_en(plan):
    return tuple(en for _, en in plan.notes)


class GoalError(ValueError):
    """The configured goals cannot be planned safely as written."""


class CatalogueError(ValueError):
    """The bundled or user-supplied catalogue is malformed."""


@dataclass(frozen=True)
class Goal:
    """One cultivation-material target, optionally pinned to a dungeon."""

    material: str
    target: int
    dungeon: str | None = None

    @property
    def label(self):
        if self.dungeon:
            return f"{self.material} × {self.target} @ {self.dungeon}"
        return f"{self.material} × {self.target}"


@dataclass(frozen=True)
class Drop:
    """One dungeon's verified drop table."""

    name: str
    category: str
    cost: int
    drops: dict
    weekly: bool = False

    def per_run(self, material):
        """Units of ``material`` per run, or 0 when this dungeon drops none."""
        value = self.drops.get(material, 0)
        return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


@dataclass(frozen=True)
class Catalogue:
    """Validated drop catalogue plus the data's own provenance note."""

    version: int
    dungeons: tuple
    weekly_dungeons: tuple
    materials: tuple
    notes: tuple

    def by_name(self, name):
        for drop in self.dungeons:
            if drop.name == name:
                return drop
        return None

    def for_material(self, material):
        """Dungeons dropping ``material``, cheapest per unit first."""
        found = [drop for drop in self.dungeons if drop.per_run(material) > 0]
        found.sort(key=lambda drop: (drop.cost / drop.per_run(material), drop.cost, drop.name))
        return tuple(found)


@dataclass(frozen=True)
class MaterialGap:
    material: str
    target: int
    owned: int

    @property
    def missing(self):
        return max(0, self.target - self.owned)


@dataclass(frozen=True)
class TrainingPlan:
    """A queue-sized plan plus the arithmetic it was derived from."""

    goals: tuple
    gaps: tuple
    entries: tuple
    planned_runs: int
    stamina: int
    weekly_used: int
    notes: tuple
    blocked: str | None = None

    @property
    def runnable(self):
        return self.blocked is None and bool(self.entries) and not self.weekly_used


def parse_goals(value):
    """Return validated goals from text lines (or an already structured list)."""
    if isinstance(value, list):
        lines = [str(entry) for entry in value]
    elif isinstance(value, str):
        lines = value.splitlines()
    else:
        raise GoalError("培养目标必须是多行文本。")
    goals = []
    seen = set()
    for index, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        material, separator, rest = line.partition("=")
        if not separator:
            raise GoalError(f"第 {index} 行缺少「材料=数量」：{line}")
        material = material.strip()
        rest = rest.strip()
        dungeon = None
        if "@" in rest:
            rest, _, dungeon = rest.partition("@")
            rest = rest.strip()
            dungeon = dungeon.strip()
        if not material:
            raise GoalError(f"第 {index} 行材料名为空。")
        if "=" in material or "=" in rest:
            raise GoalError(f"第 {index} 行包含多余的「=」。")
        if not rest.isdecimal():
            raise GoalError(f"第 {index} 行数量不是整数：{rest}")
        try:
            target = int(rest)
        except ValueError:
            raise GoalError(f"第 {index} 行数量不是整数：{rest}") from None
        if isinstance(target, bool) or not GOAL_MIN_TARGET <= target <= GOAL_MAX_TARGET:
            raise GoalError(f"第 {index} 行数量必须在 {GOAL_MIN_TARGET}–{GOAL_MAX_TARGET} 之间。")
        if dungeon is not None and dungeon not in PINNABLE_DUNGEONS:
            raise GoalError(f"第 {index} 行指定的副本不受支持：{dungeon}")
        key = material
        if key in seen:
            raise GoalError(f"第 {index} 行与前面的目标重复：{line}")
        seen.add(key)
        goals.append(Goal(material=material, target=target, dungeon=dungeon))
    if len(goals) > GOAL_MAX_GOALS:
        raise GoalError(f"培养目标最多 {GOAL_MAX_GOALS} 条。")
    return tuple(goals)


def enabled(config):
    """Only an explicit boolean True turns goal mode on."""
    return config.get(TRAINING_GOAL_MODE, False) is True


def configure(task):
    """Install the opt-in goal-mode settings on an ok-script task instance."""
    task.default_config.update(TRAINING_GOAL_DEFAULTS)
    # The goal and snapshot text are plain multi-line values; the generic
    # editor must not turn them into single-line drops.
    task.config_type[TRAINING_GOAL_MODE] = {}
    task.config_type[TRAINING_GOALS] = {"type": "text", "rows": 6}
    task.config_type[TRAINING_INVENTORY] = {"type": "text", "rows": 6}
    task.config_type[TRAINING_WEEKLY_REMAINING] = {}
    task.config_description[TRAINING_GOAL_MODE] = GOAL_MODE_HELP
    task.config_description[TRAINING_GOALS] = GOALS_HELP
    task.config_description[TRAINING_INVENTORY] = INVENTORY_HELP
    task.config_description[TRAINING_WEEKLY_REMAINING] = WEEKLY_HELP


def validation_error(key, value):
    """Return a message for an invalid goal-mode value, else None."""
    if key == TRAINING_GOAL_MODE:
        if not isinstance(value, bool):
            return "Training Goal Mode must be true or false."
        return None
    if key == TRAINING_GOALS:
        # Config validates every keystroke. Store an incomplete line verbatim
        # so the panel can show errors and a stale valid plan cannot run.
        return None if isinstance(value, str) else "Training Goals must be multi-line text."
    if key == TRAINING_INVENTORY:
        if value is not None and not isinstance(value, str):
            return "Training Inventory Snapshot must be multi-line text."
        return None
    if key == TRAINING_WEEKLY_REMAINING:
        try:
            weekly_remaining_from_config({TRAINING_WEEKLY_REMAINING: value})
        except GoalError as exc:
            return str(exc)
        return None
    return None


def weekly_remaining_from_config(config):
    """Return the weekly remaining clears, or None while the count is unknown."""
    value = config.get(TRAINING_WEEKLY_REMAINING, "")
    if value is None:
        return None
    if isinstance(value, bool):
        raise GoalError("周本剩余次数必须是 0–3 的整数或留空。")
    if isinstance(value, int):
        number = value
    else:
        text = str(value).strip()
        if not text:
            return None
        try:
            number = int(text)
        except ValueError:
            raise GoalError("周本剩余次数必须是 0–3 的整数或留空。") from None
    if not 0 <= number <= WEEKLY_SHARED_CLEARS:
        raise GoalError(f"周本剩余次数必须在 0–{WEEKLY_SHARED_CLEARS} 之间。")
    return number


def _read_json(path):
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise CatalogueError(f"无法读取培养目标目录 {path}（{type(exc).__name__}）") from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise CatalogueError(f"培养目标目录不是有效 JSON：{exc}") from exc


def load_catalogue(path=None):
    """Load and validate the drop catalogue; every unknown value fails closed."""
    target = Path(path) if path is not None else DEFAULT_CATALOGUE
    data = _read_json(target)
    if not isinstance(data, dict):
        raise CatalogueError("培养目标目录的顶层必须是对象。")
    version = data.get("version")
    if type(version) is not int or version != CATALOGUE_VERSION:
        raise CatalogueError(
            f"培养目标目录版本不受支持：{version!r}（期望 {CATALOGUE_VERSION}）")
    raw_dungeons = data.get("dungeons", {})
    if not isinstance(raw_dungeons, dict):
        raise CatalogueError("dungeons 必须是对象。")
    weekly_names = data.get("weekly_dungeons", list(TRAINING_GROUPS[WEEKLY_CATEGORY]))
    if not isinstance(weekly_names, list) or not all(isinstance(n, str) for n in weekly_names):
        raise CatalogueError("weekly_dungeons 必须是字符串数组。")
    weekly = tuple(weekly_names)
    for name in weekly:
        if name not in TRAINING_GROUPS[WEEKLY_CATEGORY]:
            raise CatalogueError(f"weekly_dungeons 里的副本不受支持：{name}")
    dungeons = []
    for name, entry in raw_dungeons.items():
        if name not in PINNABLE_DUNGEONS:
            raise CatalogueError(f"dungeons 里的副本不受支持：{name}")
        if not isinstance(entry, dict):
            raise CatalogueError(f"{name} 的掉落定义必须是对象。")
        drops = entry.get("drops", {})
        if not isinstance(drops, dict):
            raise CatalogueError(f"{name} 的 drops 必须是对象。")
        clean = {}
        for material, amount in drops.items():
            if not isinstance(material, str) or not material.strip():
                raise CatalogueError(f"{name} 的掉落材料名必须是非空字符串。")
            if type(amount) is not int or not 1 <= amount <= 99999:
                raise CatalogueError(f"{name} 的 {material} 掉落数量必须是正整数。")
            if material.strip() in clean:
                raise CatalogueError(f"{name} 掉落材料重复：{material}")
            clean[material.strip()] = amount
        dungeons.append(Drop(
            name=name, category=training_group(name),
            cost=int(training_unit(name)),
            drops=clean, weekly=training_group(name) == WEEKLY_CATEGORY,
        ))
    dungeons.sort(key=lambda drop: (drop.category, drop.name))
    materials = tuple(sorted({m for drop in dungeons for m in drop.drops}))
    provenance = data.get("provenance", {})
    notes = ()
    if isinstance(provenance, dict):
        for key in ("note_zh", "license"):
            text = provenance.get(key)
            if isinstance(text, str) and text.strip():
                notes += (text.strip(),)
    return Catalogue(
        version=version, dungeons=tuple(dungeons), weekly_dungeons=weekly,
        materials=materials, notes=notes,
    )


def gaps_for(goals, inventory):
    """Return one :class:`MaterialGap` per goal in configured order."""
    return tuple(
        MaterialGap(material=goal.material, target=goal.target,
                    owned=int(inventory.count(goal.material)))
        for goal in goals
    )


def run_cost(drop, multiplier):
    """Stamina one verified run costs for ``drop`` under ``multiplier``."""
    if multiplier == "2x":
        return drop.cost * 2
    return drop.cost


def plan(goals, inventory, catalogue, *, available, reserve=0, multiplier="auto",
         weekly_remaining=None, max_entries=QUEUE_MAX_ITEMS, max_rounds=QUEUE_MAX_ROUNDS):
    """Plan within the queue limits. Without a balance, execution enforces the reserve."""
    if (type(max_entries) is not int or not 1 <= max_entries <= QUEUE_MAX_ITEMS
            or type(max_rounds) is not int or not QUEUE_MIN_ROUNDS <= max_rounds <= QUEUE_MAX_ROUNDS):
        raise GoalError("历练队列上限无效。")
    if weekly_remaining is not None and (
            type(weekly_remaining) is not int or not 0 <= weekly_remaining <= WEEKLY_SHARED_CLEARS):
        raise GoalError("周本次数应为 0–3。")
    if not goals:
        raise GoalError("培养目标为空，请至少填写一条「材料=数量」。")
    if not getattr(inventory, "confident", False):
        reason = getattr(inventory, "reason", None) or "背包库存快照未读取或无法确认。"
        return TrainingPlan(
            goals=goals, gaps=gaps_for(goals, inventory), entries=(), planned_runs=0,
            stamina=0, weekly_used=0, notes=(), blocked=reason,
        )
    if available is not None:
        if isinstance(available, bool) or not isinstance(available, int) or available < 0:
            raise GoalError("体力读数必须是非负整数。")
        if isinstance(reserve, bool) or not isinstance(reserve, int) or reserve < 0:
            raise GoalError("预留体力必须是非负整数。")
        budget = available - reserve
        if budget <= 0:
            return TrainingPlan(
                goals=goals, gaps=gaps_for(goals, inventory), entries=(), planned_runs=0,
                stamina=0, weekly_used=0, notes=(),
                blocked=f"体力预算不足：可用 {available}，预留 {reserve}，本次不规划。",
            )
    else:
        # No stamina reading: plan by material gap only.  The queue's own
        # reserve and affordability checks still stop the run, so nothing is
        # overspent; only the pre-run estimate is unbounded.
        budget = None

    gaps = gaps_for(goals, inventory)
    notes = []
    if budget is None:
        notes.append(_note(
            "未提供体力读数，预计场数仅按材料缺口计算。",
            "No stamina reading: the plan follows the gaps and the run stops on the "
            "budget and reserve.",
        ))
    candidates = {}
    remaining = {}
    for goal, gap in zip(goals, gaps):
        if (gap.material not in inventory.counts or type(inventory.counts[gap.material]) is not int
                or not 0 <= inventory.counts[gap.material] <= training_inventory.MAX_COUNT):
            reason = f"没有 {gap.material} 的库存读数，请核对后填写，未持有请填 0。"
            return TrainingPlan(goals, gaps, (), 0, 0, 0, (_note(
                reason, f"Missing inventory count for {gap.material}. Enter zero if none."),), reason)
        if not gap.missing:
            continue
        remaining[gap.material] = gap.missing
        choices = tuple(d for d in catalogue.for_material(gap.material)
                        if goal.dungeon is None or d.name == goal.dungeon)
        candidates[gap.material] = choices
        if not choices:
            notes.append(_note(f"没有 {gap.material} 的可用掉落数据。",
                               f"No matching drop data for {gap.material}."))

    # Add one run at a time so the queue cap and all co-drops are accounted
    # for before selecting another dungeon. Never discard already billed runs.
    items = []
    spent = weekly_used = 0
    while True:
        options = []
        for material, need in remaining.items():
            if not need:
                continue
            for drop in candidates[material]:
                if drop.weekly and weekly_used >= (weekly_remaining or 0):
                    continue
                cost = run_cost(drop, multiplier)
                if budget is not None and spent + cost > budget:
                    continue
                options.append((cost / drop.per_run(material), cost, drop.name))
        if not options:
            break
        _, cost, name = min(options)
        drop = catalogue.by_name(name)
        rounds = 1
        if items and items[-1].dungeon == name and items[-1].rounds < max_rounds:
            rounds += items.pop().rounds
        elif len(items) >= max_entries:
            notes.append(_note("已达队列上限。", "Queue limit reached."))
            break
        items.append(QueueItem(drop.category, name, rounds))
        spent += cost
        weekly_used += int(drop.weekly)
        factor = 2 if multiplier == "2x" else 1
        for material in remaining:
            remaining[material] = max(0, remaining[material] - drop.per_run(material) * factor)
    planned_runs = sum(item.rounds for item in items)
    stamina = spent
    for material, need in remaining.items():
        if need:
            notes.append(_note(f"{material} 预计仍缺 {need}。",
                               f"Estimated shortfall for {material}: {need}."))
    if weekly_remaining is None:
        notes.append(_note(
            "周本剩余次数未知，本次不规划周本。",
            "The weekly remaining count is unknown, so no weekly dungeon was planned.",
        ))
    return TrainingPlan(
        goals=goals, gaps=gaps, entries=tuple(items), planned_runs=planned_runs,
        stamina=stamina, weekly_used=weekly_used, notes=tuple(notes),
    )


def configured_plan(config):
    """Build the same preview for the task and both settings panels."""
    goals = parse_goals(config.get(TRAINING_GOALS, ""))
    reading = training_inventory.load_snapshot(config, TRAINING_INVENTORY)
    return plan(goals, reading, load_catalogue(), available=None,
                multiplier=config.get("Training Claim Multiplier", "Auto"),
                weekly_remaining=weekly_remaining_from_config(config))


def plan_text(plan):
    """Compact English summary for the task-settings preview and the report."""
    if plan.blocked:
        return plan.blocked
    if not plan.entries:
        lines = ["No training run was planned for the configured goals."]
        lines.extend(f"  ! {en}" for _, en in plan.notes)
        return "\n".join(lines)
    lines = [f"Plan: {plan.planned_runs} run(s), {plan.stamina} stamina."]
    for index, item in enumerate(plan.entries, 1):
        lines.append(f"  {index}. {item.label}")
    for gap in plan.gaps:
        lines.append(f"  {gap.material}: {gap.owned}/{gap.target}")
    for _, en in plan.notes:
        lines.append(f"  ! {en}")
    return "\n".join(lines)
