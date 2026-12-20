"""Durable, fail-closed ledger for charge operations awaiting verification.

A stamina-spending click can succeed while its receipt is lost (window focus
changed, OCR read failed, process killed).  Keeping that uncertainty in memory
would forget it on restart and let the next run spend stamina again.  This
module records the planned charge on disk *before* the click is sent and only
a verified receipt - or an explicit single-record archive by the player -
removes it from the pending list.  Archived records are kept, and there is
deliberately no bulk clear operation.

The ledger is independent of ok-script's task config so a damaged task config
reset cannot unlock it.  ``src.config_guard.atomic_write_json`` provides the
same-folder temp file + replace used for crash-safe config writes.
"""
from __future__ import annotations

import json
import shutil
import threading
import time
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config_guard import atomic_write_json

LEDGER_VERSION = 1
LEDGER_DIRNAME = "recovery"
LEDGER_FILENAME = "pending_charges.json"

_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


class PendingChargeError(RuntimeError):
    """The pending-charge ledger could not be updated safely."""


@dataclass(frozen=True)
class PendingSnapshot:
    """Read-only view of the ledger, including its fail-closed error state."""

    pending: tuple[dict, ...] = ()
    archives: tuple[dict, ...] = ()
    corrupt: bool = False
    error: str = ""
    backup: str = ""

    @property
    def blocked(self) -> bool:
        return self.corrupt or bool(self.pending)


def _iso(now: float | None) -> tuple[str, float]:
    timestamp = time.time() if now is None else float(now)
    moment = datetime.fromtimestamp(timestamp, timezone.utc)
    return moment.isoformat(timespec="seconds"), timestamp


def _empty_state() -> dict:
    return {"version": LEDGER_VERSION, "next_id": 1, "pending": [], "archives": []}


def _preserve_corrupt(path: Path) -> str:
    """Keep one readable copy of a corrupt ledger without multiplying backups.

    Snapshots are taken whenever the settings panel refreshes, so a timestamped
    copy per read would fill the folder.  A fixed sibling keeps the original
    evidence once; the damaged original itself is never overwritten or reset.
    """
    backup = path.with_name(f"{path.stem}.corrupt{path.suffix}")
    try:
        if not backup.exists():
            shutil.copy2(path, backup)
        return str(backup)
    except OSError:
        return ""


def _valid_state(state: Any) -> bool:
    if not isinstance(state, dict):
        return False
    if state.get("version") != LEDGER_VERSION:
        return False
    pending = state.get("pending")
    archives = state.get("archives")
    next_id = state.get("next_id")
    if not isinstance(pending, list) or not isinstance(archives, list):
        return False
    if isinstance(next_id, bool) or not isinstance(next_id, int) or next_id < 1:
        return False
    records = pending + archives
    seen: set[str] = set()
    for record in records:
        if not isinstance(record, dict):
            return False
        record_id = record.get("id")
        if not isinstance(record_id, str) or not record_id or record_id in seen:
            return False
        seen.add(record_id)
        if not isinstance(record.get("kind"), str) or not record.get("kind"):
            return False
        if record.get("phase") not in ("prepared", "dispatched"):
            return False
    if any("resolution" not in record for record in archives):
        return False
    return True


class PendingChargeLedger:
    """Crash-safe pending-charge records for one config folder.

    ``path=None`` keeps the ledger in memory only; unit tests use it to avoid
    touching the real config folder.  Production callers should use
    :func:`default_ledger`, which resolves the active ok-script config folder.
    """

    def __init__(self, path=None):
        self.path: Path | None = Path(path) if path is not None else None
        self._memory = _empty_state()
        if self.path is not None:
            key = str(self.path.resolve())
            with _LOCKS_GUARD:
                self._lock = _LOCKS.setdefault(key, threading.RLock())
        else:
            self._lock = threading.RLock()

    # -- reads ---------------------------------------------------------------
    def snapshot(self) -> PendingSnapshot:
        with self._lock:
            state, problem = self._load()
            if problem is not None:
                return problem
            return PendingSnapshot(
                pending=tuple(deepcopy(state["pending"])),
                archives=tuple(deepcopy(state["archives"])),
            )

    def pending_records(self) -> tuple[dict, ...]:
        return self.snapshot().pending

    # -- writes --------------------------------------------------------------
    def begin(self, kind: str, *, task: str = "", detail: dict | None = None,
              expected: dict | None = None, now: float | None = None) -> dict:
        """Persist a record for a charge that is about to be attempted.

        Refuses while any record is pending or the ledger is unreadable: a
        new charge must never start until the previous uncertainty is cleared.
        Raises :class:`PendingChargeError` when the record is not safely on
        disk; callers must then not send the click.
        """
        if not isinstance(kind, str) or not kind.strip():
            raise ValueError("kind must be a non-empty string")
        with self._lock:
            state, problem = self._load()
            if problem is not None:
                raise PendingChargeError(problem.error or "pending ledger is unreadable")
            if state["pending"]:
                raise PendingChargeError(
                    "an earlier charge is still awaiting manual review")
            created_at, created_ts = _iso(now)
            record = {
                "id": f"charge-{state['next_id']:04d}",
                "kind": kind.strip(),
                "task": str(task or ""),
                "created_at": created_at,
                "created_ts": created_ts,
                "phase": "prepared",
                "dispatched_at": None,
                "detail": deepcopy(detail) if isinstance(detail, dict) else {},
                "expected": deepcopy(expected) if isinstance(expected, dict) else {},
            }
            state["next_id"] += 1
            state["pending"].append(record)
            self._save(state)
            return deepcopy(record)

    def mark_dispatched(self, record_id: str, *, now: float | None = None) -> bool:
        """Note that the click was handed to the input backend (best effort)."""
        with self._lock:
            state, problem = self._load(require_clean=True)
            record = self._find(state["pending"], record_id)
            if record is None:
                return False
            dispatched_at, _ = _iso(now)
            record["phase"] = "dispatched"
            record["dispatched_at"] = dispatched_at
            self._save(state)
            return True

    def settle(self, record_id: str, *, now: float | None = None) -> bool:
        """Archive a record whose receipt was verified; returns False if gone."""
        return self._archive(record_id, resolution="confirmed", note="", now=now)

    def archive_manually(self, record_id: str, *, note: str = "",
                         now: float | None = None) -> bool:
        """Archive one pending record after the player checked the game."""
        return self._archive(record_id, resolution="archived_by_user",
                             note=str(note or "").strip()[:500], now=now)

    # -- internals -----------------------------------------------------------
    def _archive(self, record_id: str, *, resolution: str, note: str,
                 now: float | None) -> bool:
        with self._lock:
            state, _problem = self._load(require_clean=True)
            record = self._find(state["pending"], record_id)
            if record is None:
                return False
            archived_at, archived_ts = _iso(now)
            archived = deepcopy(record)
            archived["archived_at"] = archived_at
            archived["archived_ts"] = archived_ts
            archived["resolution"] = resolution
            archived["user_note"] = note
            state["pending"] = [item for item in state["pending"]
                                if item.get("id") != record_id]
            state["archives"].append(archived)
            self._save(state)
            return True

    @staticmethod
    def _find(records: list[dict], record_id: str) -> dict | None:
        for record in records:
            if record.get("id") == record_id:
                return record
        return None

    def _lock_context(self):
        return self._lock

    def _load(self, *, require_clean: bool = False) -> tuple[dict, PendingSnapshot | None]:
        """Return ``(state, None)`` or ``(empty, corrupt_snapshot)``."""
        if self.path is None:
            state = deepcopy(self._memory)
            if not _valid_state(state):
                problem = PendingSnapshot(corrupt=True, error="待核记录状态无效")
                if require_clean:
                    raise PendingChargeError(problem.error)
                return _empty_state(), problem
            return state, None

        path = self.path
        try:
            if not path.exists():
                return _empty_state(), None
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            backup = _preserve_corrupt(path)
            problem = PendingSnapshot(
                corrupt=True,
                error=f"待核记录文件编码无效：{path}",
                backup=backup,
            )
            if require_clean:
                raise PendingChargeError(problem.error) from exc
            return _empty_state(), problem
        except OSError as exc:
            problem = PendingSnapshot(
                corrupt=True, error=f"待核记录文件无法读取：{path}（{type(exc).__name__}）")
            if require_clean:
                raise PendingChargeError(problem.error) from exc
            return _empty_state(), problem

        try:
            state = json.loads(text)
        except json.JSONDecodeError as exc:
            backup = _preserve_corrupt(path)
            problem = PendingSnapshot(
                corrupt=True,
                error=(f"待核记录文件损坏：{path}（{type(exc).__name__}）"),
                backup=backup,
            )
            if require_clean:
                raise PendingChargeError(problem.error) from exc
            return _empty_state(), problem

        if not _valid_state(state):
            backup = _preserve_corrupt(path)
            problem = PendingSnapshot(
                corrupt=True,
                error=f"待核记录文件格式不受支持或内容无效：{path}",
                backup=backup,
            )
            if require_clean:
                raise PendingChargeError(problem.error)
            return _empty_state(), problem
        return state, None

    def _save(self, state: dict) -> None:
        if self.path is None:
            self._memory = deepcopy(state)
            return
        try:
            atomic_write_json(self.path, state)
        except OSError as exc:
            raise PendingChargeError(
                f"无法写入待核记录 {self.path}（{type(exc).__name__}）；未发送领取点击"
            ) from exc


def default_ledger() -> PendingChargeLedger:
    """Ledger under the active ok-script config folder (not task config)."""
    folder = ""
    try:
        from ok import og

        app = getattr(og, "app", None)
        config = getattr(app, "config", None)
        if isinstance(config, dict):
            folder = str(config.get("config_folder") or "")
    except Exception:
        folder = ""
    if not folder:
        try:
            from ok.util.config import Config

            folder = str(getattr(Config, "config_folder", "") or "")
        except Exception:
            folder = ""
    folder = folder or "configs"
    return PendingChargeLedger(
        Path(folder) / LEDGER_DIRNAME / LEDGER_FILENAME)
