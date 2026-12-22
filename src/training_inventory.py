"""Read-only inventory snapshots used by training-goal planning.

The snapshot is data, never an action: this module parses counts and stops.  It
never clicks, buys, uses or upgrades anything, and it never writes the numbers
back to the game.  A reader that cannot identify the page uniquely must return
an *unconfident* reading that keeps whatever it already read, so planning can
refuse instead of treating "not read" as "owned: zero".

Two entry points are provided:

* :func:`parse_snapshot` for the manual ``material=amount`` text a user can copy
  from the cultivation-material page.  This is the interim input while the
  in-game page scan has no calibrated samples.
* :func:`parse_rows` for the read-only scan: it accepts ``(name, count)``
  pairs from the existing recognition layer and applies the same fail-closed
  rules, so the scan can fill this structure without a second OCR path.
"""
from dataclasses import dataclass, field

USED_MARKER = "# 已用于历练，请重新核对库存后删除此行 / Recheck inventory before removing this line"
MAX_COUNT = 99999
MAX_ROWS = 200


class InventoryError(ValueError):
    """The snapshot text cannot be parsed at all."""


@dataclass(frozen=True)
class InventoryReading:
    """Counts read from an inventory page, plus how much to trust them."""

    counts: dict = field(default_factory=dict)
    confident: bool = True
    reason: str | None = None
    notes: tuple = ()

    def count(self, material):
        value = self.counts.get(material, 0)
        return value if isinstance(value, int) and not isinstance(value, bool) else 0

    @property
    def total(self):
        return sum(self.counts.values())


def unread_reading(reason):
    """Return the explicit "we know nothing" reading used to block planning."""
    return InventoryReading(counts={}, confident=False, reason=reason, notes=())


def _check_count(text):
    text = str(text).strip()
    if not text:
        return None
    if len(text) > 5 or not text.isdecimal():
        return None
    value = int(text)
    if value < 0 or value > MAX_COUNT:
        return None
    return value


def parse_snapshot(text):
    """Parse the manual ``material=amount`` snapshot, failing closed on doubt.

    A duplicate material with a different amount makes the whole snapshot
    unconfident: the earlier value is kept and the conflicting line is reported,
    so the user can see why planning did not start.
    """
    if text is None:
        return unread_reading("未提供背包库存快照。")
    if not isinstance(text, str):
        raise InventoryError("背包库存快照必须是多行文本。")
    counts = {}
    notes = []
    conflicted = None
    rows = 0
    for index, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line == USED_MARKER:
            return unread_reading("库存快照已使用，请重新核对后删除标记行。")
        if not line or line.startswith("#"):
            continue
        rows += 1
        if rows > MAX_ROWS:
            raise InventoryError(f"背包库存快照最多 {MAX_ROWS} 行。")
        material, separator, amount = line.partition("=")
        if not separator:
            conflicted = conflicted or f"第 {index} 行缺少「材料=数量」：{line}"
            continue
        material = material.strip()
        value = _check_count(amount)
        if not material:
            conflicted = conflicted or f"第 {index} 行材料名为空。"
            continue
        if value is None:
            conflicted = conflicted or f"第 {index} 行数量无效：{amount.strip()}"
            continue
        if material in counts and counts[material] != value:
            conflicted = conflicted or (
                f"{material} 出现两个不同数量（{counts[material]} 与 {value}）。")
            continue
        counts[material] = value
    if conflicted:
        return InventoryReading(
            counts=counts, confident=False, reason=conflicted, notes=tuple(notes))
    if not counts:
        return unread_reading("背包库存快照没有可识别的材料。")
    return InventoryReading(counts=counts, confident=True, reason=None, notes=tuple(notes))


def parse_rows(rows, source="scan"):
    """Build a reading from ``(name, count)`` pairs produced by a read-only scan.

    ``count`` may be an ``int`` or the recognised digits.  An unreadable count,
    an empty name or a repeated name with a different value stops the scan: the
    reading keeps everything parsed so far and is marked unconfident.
    """
    if rows is None:
        return unread_reading("背包页面没有返回任何行。")
    counts = {}
    notes = []
    for position, row in enumerate(rows, 1):
        if position > MAX_ROWS:
            notes.append(f"{source} 返回超过 {MAX_ROWS} 行，已停止读取。")
            return InventoryReading(
                counts=counts, confident=False,
                reason=notes[-1], notes=tuple(notes))
        try:
            name, raw = row
        except (TypeError, ValueError):
            notes.append(f"第 {position} 行不是「名称, 数量」。")
            return InventoryReading(
                counts=counts, confident=False, reason=notes[-1], notes=tuple(notes))
        if not isinstance(name, str) or not name.strip():
            notes.append(f"第 {position} 行材料名无法识别。")
            return InventoryReading(
                counts=counts, confident=False, reason=notes[-1], notes=tuple(notes))
        name = name.strip()
        value = _check_count(raw)
        if value is None:
            notes.append(f"{name} 的读数无法识别：{raw!r}")
            return InventoryReading(
                counts=counts, confident=False, reason=notes[-1], notes=tuple(notes))
        if name in counts and counts[name] != value:
            notes.append(f"{name} 出现两个不同读数（{counts[name]} 与 {value}）。")
            return InventoryReading(
                counts=counts, confident=False, reason=notes[-1], notes=tuple(notes))
        counts[name] = value
    if not counts:
        return unread_reading(f"{source} 没有读到任何材料。")
    return InventoryReading(counts=counts, confident=True, reason=None, notes=tuple(notes))


def load_snapshot(config, key="Training Inventory Snapshot"):
    """Read the configured snapshot text, treating a missing key as unread."""
    text = config.get(key)
    if text is None or (isinstance(text, str) and not text.strip()):
        return unread_reading(
            "未提供背包库存快照；培养目标模式需要先读取或粘贴库存。")
    return parse_snapshot(text)

def read_visible_materials(words, materials):
    """Accept only unique, self-contained OCR rows on the materials page."""
    import re

    labels = [text for text, _, _ in words]
    if (labels.count("背包") != 1 or labels.count("养成材料") != 1
            or any(text in labels for text in ("购买", "确认使用", "升级确认"))):
        return unread_reading("无法确定背包养成材料页。")
    rows = []
    for material in materials:
        pattern = re.compile(re.escape(material) + r"[×xX:=：]([0-9]{1,5})")
        matches = [m[1] for label in labels if (m := pattern.fullmatch(label))]
        if len(matches) != 1 or sum(label.startswith(material) for label in labels) != 1:
            partial = parse_rows(rows)
            return InventoryReading(partial.counts, False, f"{material} 没有唯一的同行数量。")
        rows.append((material, matches[0]))
    return parse_rows(rows)


def scan_visible(session, materials):
    """Two read-only observations. Even a match is for human review only."""
    from src.daily_rewards_reader import RewardsReader, normalize_frame

    reader = RewardsReader(task=session.task)
    previous = None
    for _ in range(2):
        if session.stopped() or not session.foreground():
            return InventoryReading(previous or {}, False, "已停止或游戏不在前台。")
        frame = normalize_frame(session.capture())
        if frame is None:
            return InventoryReading(previous or {}, False, "没有有效的背包画面。")
        height, width = frame.shape[:2]
        words = reader.words(frame, 0, 0, width, height, threshold=.93)
        reading = read_visible_materials(words, materials)
        if session.stopped() or not session.foreground():
            return InventoryReading(previous or {}, False, "读取期间停止或失焦。")
        if not reading.confident:
            return InventoryReading(previous or reading.counts, False, reading.reason)
        if previous is not None:
            if previous != reading.counts:
                return InventoryReading(previous, False, "两次背包读数不一致。")
            return reading
        previous = reading.counts
        session.sleep(.2)
