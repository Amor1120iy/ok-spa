"""Read-only local run statistics: one durable row per task run.

Every one-time task run appends one record to ``reports/run_stats/runs.json``:
the task, its scope (dungeon / hotel room / difficulty), start and end
wall-clock time, the outcome, how many pending rewards were settled, and the
known consumption and income.  Unknown amounts stay ``None`` and are reported
as unknown instead of being estimated.

Failure containment is the hard requirement: a missing folder, a corrupt file
or a failed write must never raise into a task and must never touch the
pending-charge ledger.  Nothing here claims, consumes or buys game items; the
module only remembers what a task already did.

The mixin wraps ``run`` at the same level ``TaskDiagnosticsMixin`` does, so a
task gets its row without copying code and without a second scheduler or
timer of its own.
"""

from __future__ import annotations

import csv
import functools
import io
import json
import time
from pathlib import Path

from ok import TriggerTask
from ok.task.exceptions import TaskDisabledException

from src.config_guard import atomic_write_json

STATS_VERSION = 1
STATS_DIRNAME = "run_stats"
STATS_FILENAME = "runs.json"
MAX_RECORDS = 5000

RESULT_COMPLETED = "completed"
RESULT_STOPPED = "stopped"
RESULT_FAILED = "failed"
RESULT_INTERRUPTED = "interrupted"
RESULTS = (RESULT_COMPLETED, RESULT_STOPPED, RESULT_FAILED, RESULT_INTERRUPTED)

CSV_COLUMNS = (
    "run_id",
    "task",
    "scope",
    "mode",
    "result",
    "started_at",
    "ended_at",
    "duration_s",
    "settled",
    "consumption",
    "income",
    "unknown",
)


def stats_dir(directory=None) -> Path:
    """Return the statistics folder; ``directory`` is injectable for tests."""

    if directory is not None:
        return Path(directory)
    return Path(__file__).resolve().parent.parent / "reports" / STATS_DIRNAME


def _iso(ts: float) -> str:
    """Format one timestamp with the local UTC offset so CSV rows stay readable."""

    local = time.localtime(ts)
    offset = time.strftime("%z", local) or "+0000"
    return f"{time.strftime('%Y-%m-%dT%H:%M:%S', local)}{offset[:3]}:{offset[3:]}"


def _clean_name(value, limit: int = 96) -> str:
    """Normalize one label and keep statistics free of paths and ids."""

    text = str(value or "").strip().replace("\\", "/")
    # A stored label must never carry a personal path.  Absolute paths and
    # drive-letter paths collapse to their last component; a relative
    # ``Category/Dungeon`` scope keeps its separator.
    if text.startswith(("/", "./", "../", "~")) or ":" in text.split("/", 1)[0]:
        text = text.rstrip("/").rsplit("/", 1)[-1]
    return text[:limit]


def _clean_amount(value):
    """Accept only a finite real number; everything else is unknown."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value != value or value in (float("inf"), float("-inf")):
        return None
    return round(float(value), 3)


class RunRecord:
    """Mutable record for one run; the task fills in what it already knows."""

    def __init__(self, *, task="", task_id="", scope="", mode="", started_ts=None):
        self.task = _clean_name(task)
        self.task_id = _clean_name(task_id, 160)
        self.scope = _clean_name(scope)
        self.mode = _clean_name(mode)
        self.started_ts = float(started_ts if started_ts is not None else time.time())
        self.consumption: dict[str, float | None] = {}
        self.income: dict[str, float | None] = {}
        self.settled = 0
        self.settled_kinds: dict[str, int] = {}
        self.unknown: list[str] = []
        self.notes: list[str] = []

    # -- what a task reports -------------------------------------------------
    def add_consumption(self, resource, amount=None) -> None:
        """Record one known spend, or mark ``resource`` unknown when amount is None."""

        name = _clean_name(resource, 40)
        if not name:
            return
        value = _clean_amount(amount)
        previous = self.consumption.get(name)
        if value is None:
            self.consumption[name] = None
            self.mark_unknown(f"consumption.{name}")
            return
        if previous is None and name in self.consumption:
            return
        self.consumption[name] = round((previous or 0) + value, 3)

    def add_income(self, resource, amount=None) -> None:
        """Record one known gain, or mark ``resource`` unknown when amount is None."""

        name = _clean_name(resource, 40)
        if not name:
            return
        value = _clean_amount(amount)
        previous = self.income.get(name)
        if value is None:
            self.income[name] = None
            self.mark_unknown(f"income.{name}")
            return
        if previous is None and name in self.income:
            return
        self.income[name] = round((previous or 0) + value, 3)

    def add_settled(self, count=1, kind="") -> None:
        """Note one reward whose pending charge was settled during this run."""

        try:
            amount = int(count)
        except (TypeError, ValueError):
            return
        if amount <= 0:
            return
        self.settled += amount
        label = _clean_name(kind, 40)
        if label:
            self.settled_kinds[label] = self.settled_kinds.get(label, 0) + amount

    def mark_unknown(self, field) -> None:
        label = _clean_name(field, 60)
        if label and label not in self.unknown:
            self.unknown.append(label)

    def note(self, text) -> None:
        label = _clean_name(text, 120)
        if label and label not in self.notes and len(self.notes) < 12:
            self.notes.append(label)

    # -- serialization -------------------------------------------------------
    def run_id(self) -> str:
        tail = self.task_id.rsplit(".", 1)[-1] or "task"
        return f"{int(self.started_ts * 1000)}-{tail}"

    def payload(self, result: str, ended_ts=None) -> dict:
        end = float(ended_ts if ended_ts is not None else time.time())
        return {
            "run_id": self.run_id(),
            "task": self.task,
            "task_id": self.task_id,
            "scope": self.scope,
            "mode": self.mode,
            "result": result if result in RESULTS else RESULT_FAILED,
            "started_at": _iso(self.started_ts),
            "started_ts": round(self.started_ts, 3),
            "ended_at": _iso(end),
            "ended_ts": round(end, 3),
            "duration_s": max(0.0, round(end - self.started_ts, 3)),
            "settled": int(self.settled),
            "settled_kinds": dict(sorted(self.settled_kinds.items())),
            "consumption": dict(sorted(self.consumption.items())),
            "income": dict(sorted(self.income.items())),
            "unknown": sorted(set(self.unknown)),
            "notes": list(self.notes),
        }


class RunStatsStore:
    """Best-effort store: reading and writing never raise into a task."""

    def __init__(self, directory=None, *, filename=STATS_FILENAME, max_records=MAX_RECORDS):
        self.directory = stats_dir(directory)
        self.path = self.directory / filename
        self.max_records = max(1, int(max_records))
        self.read_blocked = False

    def _empty(self) -> dict:
        return {"version": STATS_VERSION, "runs": []}

    def read(self) -> dict:
        # ``utf-8-sig`` accepts a BOM that the editor may have added while a
        # genuinely undecodable file is quarantined instead of overwritten.
        self.read_blocked = False
        try:
            text = self.path.read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            return self._empty()
        except UnicodeDecodeError:
            self._quarantine()
            return self._empty()
        except OSError:
            # An unreadable file must not be replaced by a write later on.
            self.read_blocked = True
            return self._empty()
        try:
            payload = json.loads(text)
        except (ValueError, TypeError):
            self._quarantine()
            return self._empty()
        runs = payload.get("runs") if isinstance(payload, dict) else None
        if not isinstance(runs, list):
            self._quarantine()
            return self._empty()
        return {"version": STATS_VERSION, "runs": [r for r in runs if isinstance(r, dict)]}

    def records(self) -> list[dict]:
        return self.read()["runs"]

    def _quarantine(self) -> None:
        """Move a corrupt file aside so the next run can start cleanly."""

        try:
            stamp = time.strftime("%Y%m%d-%H%M%S")
            target = self.path.with_name(f"{self.path.stem}.corrupt-{stamp}.json")
            self.path.replace(target)
        except OSError:
            pass

    def append(self, record) -> bool:
        if not isinstance(record, dict):
            return False
        try:
            runs = self.read()["runs"]
            if self.read_blocked:
                return False
            runs.append(record)
            if len(runs) > self.max_records:
                runs = runs[-self.max_records:]
            return bool(atomic_write_json(self.path, {"version": STATS_VERSION, "runs": runs}))
        except Exception:
            return False

    def clear(self) -> bool:
        try:
            return bool(atomic_write_json(self.path, self._empty()))
        except Exception:
            return False


def default_store() -> RunStatsStore:
    return RunStatsStore()


def summarise(records) -> list[dict]:
    """Group records by task and scope; unknown amounts stay unknown."""

    groups: dict[tuple[str, str], dict] = {}
    for record in records or ():
        if not isinstance(record, dict):
            continue
        key = (str(record.get("task") or ""), str(record.get("scope") or ""))
        group = groups.get(key)
        if group is None:
            group = groups[key] = {
                "task": key[0],
                "scope": key[1],
                "runs": 0,
                RESULTS[0]: 0,
                RESULTS[1]: 0,
                RESULTS[2]: 0,
                RESULTS[3]: 0,
                "duration_total_s": 0.0,
                "duration_known_runs": 0,
                "settled": 0,
                "consumption": {},
                "income": {},
                "unknown": set(),
            }
        group["runs"] += 1
        result = record.get("result")
        if result in RESULTS:
            group[result] = group.get(result, 0) + 1
        duration = _clean_amount(record.get("duration_s"))
        if duration is not None:
            group["duration_total_s"] += duration
            group["duration_known_runs"] += 1
        try:
            group["settled"] += int(record.get("settled") or 0)
        except (TypeError, ValueError):
            pass
        for field in ("consumption", "income"):
            amounts = record.get(field)
            if not isinstance(amounts, dict):
                continue
            for name, amount in amounts.items():
                label = _clean_name(name, 40)
                if not label:
                    continue
                value = _clean_amount(amount)
                bucket = group[field]
                if value is None:
                    bucket[label] = None
                elif label not in bucket:
                    bucket[label] = value
                elif bucket[label] is not None:
                    bucket[label] = round(bucket[label] + value, 3)
        for name in record.get("unknown") or ():
            label = _clean_name(name, 60)
            if label:
                group["unknown"].add(label)

    rows = []
    for group in groups.values():
        known = group["duration_known_runs"]
        group["duration_total_s"] = round(group["duration_total_s"], 3)
        group["avg_duration_s"] = round(group["duration_total_s"] / known, 3) if known else None
        group["unknown"] = sorted(group["unknown"])
        rows.append(group)
    rows.sort(key=lambda row: (row["task"], row["scope"]))
    return rows


def _cell(value) -> str:
    if value is None:
        return "unknown"
    if isinstance(value, dict):
        return json.dumps({k: ("unknown" if v is None else v) for k, v in sorted(value.items())},
                          ensure_ascii=False, sort_keys=True)
    if isinstance(value, (list, tuple)):
        return json.dumps(list(value), ensure_ascii=False)
    return str(value)


def _csv_cell(value) -> str:
    """Keep spreadsheets from evaluating a cell that starts like a formula."""

    text = _cell(value)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def csv_text(records) -> str:
    """Return the export as CSV text; it carries no account, uid or file paths."""

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(CSV_COLUMNS)
    for record in records or ():
        if not isinstance(record, dict):
            continue
        writer.writerow([
            _csv_cell(record.get("run_id")),
            _csv_cell(record.get("task")),
            _csv_cell(record.get("scope")),
            _csv_cell(record.get("mode")),
            _csv_cell(record.get("result")),
            _csv_cell(record.get("started_at")),
            _csv_cell(record.get("ended_at")),
            _csv_cell(record.get("duration_s")),
            _csv_cell(record.get("settled")),
            _csv_cell(record.get("consumption")),
            _csv_cell(record.get("income")),
            _csv_cell(record.get("unknown")),
        ])
    return buffer.getvalue()


def export_csv(records, path) -> Path | None:
    """Write the CSV best-effort and return its path, or None on any failure."""

    try:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(csv_text(records), encoding="utf-8-sig", newline="")
        return target
    except (OSError, UnicodeEncodeError, TypeError, ValueError):
        return None


def export_default(store: RunStatsStore | None = None):
    """Export every stored record next to the store; None when it cannot."""

    store = store or default_store()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    return export_csv(store.records(), store.directory / f"runs-{stamp}.csv")


# -- task integration --------------------------------------------------------


def _call_label(task, name: str) -> str:
    getter = getattr(task, name, None)
    if not callable(getter):
        return ""
    try:
        return _clean_name(getter())
    except Exception:
        return ""


def _begin(task):
    try:
        record = RunRecord(
            task=getattr(task, "name", "") or type(task).__name__,
            task_id=f"{type(task).__module__}.{type(task).__name__}",
            scope=_call_label(task, "run_scope"),
            mode=_call_label(task, "run_mode"),
        )
    except Exception:
        return None
    try:
        task.run_stats = record
    except Exception:
        pass
    return record


def _finish(task, record, result: str) -> None:
    if record is None:
        return
    try:
        store = getattr(task, "run_stats_store", None) or default_store()
        store.append(record.payload(result))
    except Exception:
        pass


def _wrap_run(original):
    @functools.wraps(original)
    def wrapped(self, *args, **kwargs):
        if isinstance(self, TriggerTask):
            return original(self, *args, **kwargs)
        # ``AutoDailyTask.run`` calls ``super().run()`` on ``AutoEstateTask``,
        # which the mixin wraps as well.  An already active record means this
        # run belongs to the outer one: pass through instead of writing a
        # second row (and clearing the outer record on the way out).
        if getattr(self, "run_stats", None) is not None:
            return original(self, *args, **kwargs)
        record = _begin(self)
        try:
            try:
                result = original(self, *args, **kwargs)
            except TaskDisabledException:
                _finish(self, record, RESULT_STOPPED)
                raise
            except (KeyboardInterrupt, SystemExit, GeneratorExit):
                _finish(self, record, RESULT_INTERRUPTED)
                raise
            except BaseException:
                _finish(self, record, RESULT_FAILED)
                raise
            # A task reports failure by returning False; None and truthy
            # values keep meaning "finished".
            _finish(self, record,
                    RESULT_FAILED if result is False else RESULT_COMPLETED)
            return result
        finally:
            try:
                self.run_stats = None
            except Exception:
                pass

    wrapped._okspa_stats_wrapped = True
    return wrapped


class RunStatsMixin:
    """Record one statistics row for every run of a one-time task."""

    run_stats_store = None

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        run = cls.__dict__.get("run")
        if run is None:
            run = getattr(cls, "run", None)
        if callable(run) and not getattr(run, "_okspa_stats_wrapped", False):
            cls.run = _wrap_run(run)

    def run_scope(self) -> str:
        """Return the dungeon / room this run targets, when it has one."""

        return ""

    def run_mode(self) -> str:
        """Return the task mode shown in statistics, when it has one."""

        return ""

    def record_settled(self, count=1, kind="") -> None:
        record = getattr(self, "run_stats", None)
        if record is not None:
            record.add_settled(count, kind)

    def record_consumption(self, resource, amount=None) -> None:
        record = getattr(self, "run_stats", None)
        if record is not None:
            record.add_consumption(resource, amount)

    def record_income(self, resource, amount=None) -> None:
        record = getattr(self, "run_stats", None)
        if record is not None:
            record.add_income(resource, amount)

    def record_unknown(self, field) -> None:
        record = getattr(self, "run_stats", None)
        if record is not None:
            record.mark_unknown(field)
