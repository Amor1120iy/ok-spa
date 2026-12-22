"""Optional account entries for saved-login rotation, kept keyed by masked identity.

The game client keeps its own saved logins; ok-spa never stores or types a
password or a verification code.  What this module keeps is the minimum needed
to recognise an account again: the visible part of the phone number (first
three digits plus the last four), a masked UID, and the per-account task
metadata (selected profile and training goals/inventory).

Nothing here writes a full phone number or a full UID: :func:`mask_uid` reduces
an entered UID to ``first two + *** + last two`` before it is stored, and
comparisons later run between two masked values.  Entries live in
``configs/accounts.json`` beside the app's other runtime configs, are optional,
and stay disabled until the user turns rotation on.

Rotation itself is decided by :mod:`src.account_switch`; this module only
validates and persists the entries and applies an account's metadata to a task
config.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import json
import logging
from pathlib import Path
import re
from typing import Iterable, Mapping

from src.config_guard import atomic_write_json, backup_corrupt_json

logger = logging.getLogger(__name__)

VERSION = 1
FILENAME = "accounts.json"

PHONE_PREFIX_DIGITS = 3
PHONE_SUFFIX_DIGITS = 4
UID_MIN_DIGITS = 6
UID_MAX_DIGITS = 12
MAX_ENTRIES = 12
MAX_LABEL = 32

PROFILE_CHOICES = ("A", "B")

#: Task-config keys an account can own.  A key is only written when the task
#: config already declares it, so this keeps working before the plan and goal
#: features are merged and never invents a setting.
PROFILE_KEY = "Selected Profile"
GOAL_MODE_KEY = "Training Goal Mode"
GOALS_KEY = "Training Goals"
INVENTORY_KEY = "Training Inventory Snapshot"

_UID_MASKED = re.compile(r"^\d{2}\*{3}\d{2}$")
#: Strings a hand-edited file might carry for a boolean; everything else is false.
_TRUE_WORDS = {"true", "1", "yes", "on"}
_UID_PREFIX = re.compile(r"(?i)^\s*uid\s*[:：]?\s*")


class AccountError(ValueError):
    """An account entry or the account file is not usable."""


def _digits(value, length: int | None = None) -> str:
    text = str(value or "").strip()
    if not text.isdigit():
        raise AccountError("请只输入数字")
    if length is not None and len(text) != length:
        raise AccountError(f"需要 {length} 位数字")
    return text


def mask_uid(value) -> str:
    """Reduce a UID (or an already masked UID) to ``12***89``.

    A full UID is never stored; the masked form is enough to tell two accounts
    apart and to verify the identity the game shows in the open world.
    """
    text = _UID_PREFIX.sub("", str(value or "")).strip()
    if _UID_MASKED.match(text):
        return text
    digits = text.replace(" ", "")
    if not digits.isdigit() or not UID_MIN_DIGITS <= len(digits) <= UID_MAX_DIGITS:
        raise AccountError(
            f"UID 需要 {UID_MIN_DIGITS}–{UID_MAX_DIGITS} 位数字，或已脱敏的 12***89 形式"
        )
    return f"{digits[:2]}***{digits[-2:]}"


def as_bool(value) -> bool:
    """Read a JSON boolean strictly; ``"false"`` must not count as enabled."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return value == 1
    if isinstance(value, str):
        return value.strip().lower() in _TRUE_WORDS
    return False


def mask_phone(prefix, suffix) -> str:
    """Join the stored phone parts into the display form ``123****5678``."""
    return f"{prefix}****{suffix}"


@dataclass(frozen=True)
class AccountEntry:
    """One account, identified only by its visible phone parts and masked UID."""

    label: str
    phone_prefix: str
    phone_suffix: str
    uid: str
    profile: str = "A"
    goals: str = ""
    inventory: str = ""

    @property
    def phone(self) -> str:
        return mask_phone(self.phone_prefix, self.phone_suffix)

    def with_metadata(self, profile: str, goals: str, inventory: str) -> "AccountEntry":
        return replace(self, profile=profile, goals=goals, inventory=inventory)


def normalize_entry(payload: Mapping | AccountEntry) -> AccountEntry:
    """Validate one entry; raise :class:`AccountError` with a readable reason."""
    if isinstance(payload, AccountEntry):
        payload = {
            "label": payload.label,
            "phone_prefix": payload.phone_prefix,
            "phone_suffix": payload.phone_suffix,
            "uid": payload.uid,
            "profile": payload.profile,
            "goals": payload.goals,
            "inventory": payload.inventory,
        }
    if not isinstance(payload, Mapping):
        raise AccountError("账号条目必须是对象")
    label = str(payload.get("label") or "").strip()
    if not label:
        raise AccountError("账号名称不能为空")
    if len(label) > MAX_LABEL:
        raise AccountError(f"账号名称最多 {MAX_LABEL} 个字符")
    prefix = _digits(payload.get("phone_prefix"), PHONE_PREFIX_DIGITS)
    suffix = _digits(payload.get("phone_suffix"), PHONE_SUFFIX_DIGITS)
    uid = mask_uid(payload.get("uid"))
    profile = str(payload.get("profile") or "A").strip().upper() or "A"
    if profile not in PROFILE_CHOICES:
        raise AccountError("方案只能是 A 或 B")
    goals = str(payload.get("goals") or "").strip()
    inventory = str(payload.get("inventory") or "").strip()
    return AccountEntry(
        label=label, phone_prefix=prefix, phone_suffix=suffix, uid=uid,
        profile=profile, goals=goals, inventory=inventory,
    )


def payload_of(entry: AccountEntry) -> dict:
    return {
        "label": entry.label,
        "phone_prefix": entry.phone_prefix,
        "phone_suffix": entry.phone_suffix,
        "uid": entry.uid,
        "profile": entry.profile,
        "goals": entry.goals,
        "inventory": entry.inventory,
    }


def validate_entries(entries: Iterable) -> tuple[AccountEntry, ...]:
    """Normalize every entry and reject a duplicate label, phone or masked UID."""
    resolved = [normalize_entry(entry) for entry in entries]
    if len(resolved) > MAX_ENTRIES:
        raise AccountError(f"最多保存 {MAX_ENTRIES} 个账号")
    for field, name in (
        ("label", "账号名称"),
        ("phone", "手机号前 3 后 4"),
        ("uid", "UID"),
    ):
        seen = set()
        for entry in resolved:
            value = entry.phone if field == "phone" else getattr(entry, field)
            if value in seen:
                raise AccountError(f"{name}重复：{value}")
            seen.add(value)
    return tuple(resolved)


@dataclass(frozen=True)
class AccountState:
    """What was read from the account file, including why it could not be used."""

    entries: tuple[AccountEntry, ...] = ()
    enabled: bool = False
    rotation: tuple[str, ...] = ()
    warning: str = ""

    def order(self) -> tuple[AccountEntry, ...]:
        """Entries in rotation order; unknown labels are dropped."""
        by_label = {entry.label: entry for entry in self.entries}
        ordered = [by_label[label] for label in self.rotation if label in by_label]
        if ordered:
            return tuple(ordered)
        return tuple(self.entries)


def default_book_path() -> Path:
    """Accounts live beside the app's other runtime configs, not a task config."""
    folder = ""
    try:
        from ok import og

        config = getattr(getattr(og, "app", None), "config", None)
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
    return Path(folder or "configs") / FILENAME


class AccountBook:
    """Crash-safe JSON persistence for the optional account entries."""

    def __init__(self, path=None):
        self.path = Path(path) if path is not None else default_book_path()

    def load(self) -> AccountState:
        """Read the entries; never raise for a missing, corrupt or invalid file."""
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return AccountState()
        except (json.JSONDecodeError, UnicodeDecodeError):
            backup_corrupt_json(self.path)
            logger.warning("unreadable accounts file %s; ignoring it", self.path)
            return AccountState(warning="corrupt")
        except OSError as error:
            logger.warning("could not read accounts file %s: %s", self.path, error)
            return AccountState(warning="unreadable")
        if not isinstance(raw, dict) or raw.get("version", VERSION) != VERSION:
            logger.warning("invalid accounts structure in %s; ignoring it", self.path)
            return AccountState(warning="invalid")
        raw_entries = raw.get("entries")
        if raw_entries is None:
            raw_entries = []
        if not isinstance(raw_entries, list):
            logger.warning("invalid entries list in %s; ignoring it", self.path)
            return AccountState(warning="invalid")
        try:
            entries = validate_entries(raw_entries)
        except (AccountError, TypeError, ValueError) as error:
            logger.warning("invalid accounts in %s (%s); ignoring them", self.path, error)
            return AccountState(warning="invalid")
        rotation = raw.get("rotation")
        if not isinstance(rotation, list):
            rotation = ()
        enabled = as_bool(raw.get("enabled"))
        return AccountState(
            entries=entries, enabled=enabled,
            rotation=tuple(str(label) for label in rotation if isinstance(label, str)),
        )

    def save(self, entries, *, enabled: bool = False, rotation=None) -> AccountState:
        """Validate and atomically persist the entries; return what was written."""
        resolved = validate_entries(entries)
        labels = [entry.label for entry in resolved]
        order = [str(label) for label in (rotation or labels)]
        order = [label for label in order if label in labels]
        for label in labels:
            if label not in order:
                order.append(label)
        payload = {
            "version": VERSION,
            "enabled": bool(enabled),
            "rotation": order,
            "entries": [payload_of(entry) for entry in resolved],
        }
        atomic_write_json(self.path, payload)
        return AccountState(
            entries=resolved, enabled=bool(enabled), rotation=tuple(order),
        )


def apply_account(config, entry: AccountEntry) -> tuple[str, ...]:
    """Write one account's metadata into a task config.

    Only keys the task config already declares are written, so this works
    before the plan and goal features land and never adds an unknown setting.
    Every owned key is written on every switch — an account with no goals
    clears the goal fields instead of inheriting the previous account's.

    ``Selected Profile`` is currently a stored placeholder: no task on ``main``
    declares it yet, so it is written only once the task-profile feature adds
    the key.  The UI and :mod:`docs` say so instead of promising a switch.
    """
    if not isinstance(config, dict):
        raise AccountError("任务配置不可用")
    wanted = (
        (PROFILE_KEY, entry.profile),
        (GOAL_MODE_KEY, bool(entry.goals)),
        (GOALS_KEY, entry.goals),
        (INVENTORY_KEY, entry.inventory),
    )
    written = []
    for key, value in wanted:
        if key in config:
            config[key] = value
            written.append(key)
    return tuple(written)
