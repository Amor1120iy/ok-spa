"""Durable gate for a City Estate income click whose receipt is not yet verified.

The pending record is written before the click and removed only after the
screen proves the exact income receipt. Any crash, timeout, ambiguous text or
unexpected balance leaves the gate closed across runs. Clearing is deliberately
a manual file operation, not a task config switch.
"""
import json
import os
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

DEFAULT_PATH = Path("configs/estate-guard.json")


class EstateGuard:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else DEFAULT_PATH

    @staticmethod
    def _now():
        return datetime.now().astimezone().isoformat(timespec="seconds")

    def load(self):
        """Return state; unreadable or malformed state counts as a closed gate."""
        blank = {"version": 1, "pending": None, "last_verified": None}
        if not self.path.exists():
            return blank
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {**blank, "pending": {"invalid": True}}
        if not isinstance(data, dict):
            return {**blank, "pending": {"invalid": True}}
        pending = data.get("pending")
        if pending is not None and not isinstance(pending, dict):
            pending = {"invalid": True}
        return {"version": 1, "pending": pending, "last_verified": data.get("last_verified")}

    def pending(self):
        return self.load().get("pending")

    def _write(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def arm(self, before):
        """Close the gate before a click; raises if the state cannot be stored."""
        data = self.load()
        if data.get("pending"):
            raise RuntimeError("A pending estate submission already exists.")
        data["pending"] = {
            "armed_at": self._now(),
            "kind": "ordinary_income",
            "before": asdict(before),
        }
        self._write(data)

    def confirm(self, before, after, note):
        """Open the gate and keep a compact last-verified record."""
        data = self.load()
        data["pending"] = None
        data["last_verified"] = {
            "at": self._now(),
            "kind": "ordinary_income",
            "before": asdict(before),
            "after": asdict(after),
            "note": note,
        }
        self._write(data)
