"""Write-ahead resource ledger for one task profile run.

Tasks still keep their own per-click pending-charge records.  This ledger sits
one level up: before a step that may spend stamina or leisure passes, it
records which resource kinds that step may touch and only settles after the
step reports a confirmed result.  An unfinished step stays pending so a later
Resume cannot replay it; only Confirm and Skip archives it.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from src.config_guard import atomic_write_json

RESOURCE_KINDS = ("energy", "leisure", "item")
RESOURCE_BY_CHARGE = {
    "training": "energy",
    "training_claim": "energy",
    "coffee": "leisure",
    "red_vine": "leisure",
    "activity_reward": "item",
}


class ProfileLedgerError(RuntimeError):
    pass


def _now_iso(now=None):
    moment = datetime.fromtimestamp(time.time() if now is None else float(now), timezone.utc)
    return moment.isoformat(timespec="seconds")


def _empty():
    return {"version": 1, "pending": None, "archives": [], "totals": {}}


def _valid(state):
    if not isinstance(state, dict) or state.get("version") != 1:
        return False
    pending = state.get("pending")
    archives = state.get("archives")
    totals = state.get("totals")
    if pending is not None and not isinstance(pending, dict):
        return False
    if not isinstance(archives, list) or not isinstance(totals, dict):
        return False
    if any(not isinstance(item, dict) for item in archives):
        return False
    for value in totals.values():
        if type(value) is not int or value < 0:
            return False
    return True


class ProfileLedger:
    """Durable per-profile resource records with a fail-closed pending slot."""

    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.RLock()

    def snapshot(self):
        with self._lock:
            state, problem = self._load()
            if problem:
                return {"corrupt": True, "error": problem, "blocked": True,
                        "pending": None, "archives": (), "totals": {}}
            return {
                "corrupt": False, "error": "", "blocked": state["pending"] is not None,
                "pending": dict(state["pending"]) if state["pending"] else None,
                "archives": tuple(state["archives"]),
                "totals": dict(state["totals"]),
            }

    def begin(self, cycle, step, resources, *, now=None):
        with self._lock:
            state, problem = self._load(require_clean=True)
            if state["pending"]:
                raise ProfileLedgerError("The previous step resource result is not checked yet; the plan cannot continue.")
            record = {
                "cycle": int(cycle),
                "step": str(step),
                "resources": sorted(set(resources)),
                "started_at": _now_iso(now),
                "resolution": None,
            }
            state["pending"] = record
            self._save(state)
            return dict(record)

    def settle(self, consumed=None, *, now=None):
        """Archive the pending record after a confirmed step."""
        return self._finish("confirmed", consumed or {}, "", now)

    def skip(self, note="", *, now=None):
        """Archive the pending record after the user confirmed it manually."""
        return self._finish("skipped_by_user", {}, str(note or "")[:500], now)

    def _finish(self, resolution, consumed, note, now):
        with self._lock:
            state, problem = self._load(require_clean=True)
            pending = state["pending"]
            if pending is None:
                raise ProfileLedgerError("There is no pending resource record to resolve.")
            for resource, amount in consumed.items():
                if resource not in RESOURCE_KINDS:
                    raise ProfileLedgerError(f"Unknown resource kind: {resource}.")
                if type(amount) is not int or amount < 0:
                    raise ProfileLedgerError("A resource amount must be a non-negative integer.")
            archived = dict(pending)
            archived.update(
                resolution=resolution,
                finished_at=_now_iso(now),
                consumed={k: v for k, v in consumed.items() if v},
                note=note,
            )
            state["pending"] = None
            state["archives"].append(archived)
            for resource, amount in archived["consumed"].items():
                state["totals"][resource] = state["totals"].get(resource, 0) + amount
            self._save(state)
            return dict(archived)

    def _load(self, *, require_clean=False):
        try:
            if not self.path.exists():
                return _empty(), None
            state = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeError) as exc:
            problem = f"The profile resource ledger cannot be read or is corrupt ({type(exc).__name__})."
            if require_clean:
                raise ProfileLedgerError(problem) from exc
            return _empty(), problem
        if not _valid(state):
            problem = "The profile resource ledger has an invalid shape."
            if require_clean:
                raise ProfileLedgerError(problem)
            return _empty(), problem
        return state, None

    def _save(self, state):
        try:
            atomic_write_json(self.path, state)
        except OSError as exc:
            raise ProfileLedgerError("The profile resource ledger cannot be written.") from exc
