"""Privacy-masked failure frames for the one-click daily runners.

Daily modules catch their own section errors so one failed step does not stop
the others.  Those errors never reach ok-script's task-exception hook, which
is why the generic ``screenshots/error`` capture does not run for them.  Save
the frame here instead, before the runner leaves the failed page.

Only a privacy-masked PNG and a small JSON sidecar are written.  The raw frame
is never persisted.  A diagnostics failure must never replace the original
task error, so callers catch errors from this module and add a report note.
"""
from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import re
import uuid

import cv2

from src.daily_rewards_reader import normalize_frame
from src.screenshot_diagnostic import DEFAULT_MASKS, mask_private, parse_region


DIAGNOSTICS_DIR = Path(__file__).resolve().parent.parent / "reports" / "daily" / "diagnostics"
_SAFE_NAME = re.compile(r"[^A-Za-z0-9_-]+")


def _safe_token(value, fallback):
    token = _SAFE_NAME.sub("_", str(value or "")).strip("_")
    return (token[:32] or fallback)


def _display_path(path):
    """Prefer a portable, project-relative path in reports and task messages."""
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except (OSError, ValueError):
        return path.name


def save_failure_diagnostic(frame, section, *, code="", error="", details=None,
                            directory=None, now=None):
    """Save one masked failure frame and its sidecar; return the report path.

    ``frame`` is normalized to the same 1280x720 client image the daily readers
    use.  Frames that cannot be normalized raise ``ValueError`` instead of
    writing an unknown picture.  ``directory`` is injectable for offline tests;
    production uses ``reports/daily/diagnostics``.  ``details`` is optional
    recognizer evidence (for example, the last page seen by the training
    flow); it is stored only in the JSON sidecar, never in the filename.
    """
    image = normalize_frame(frame)
    if image is None:
        raise ValueError("No usable 16:9 frame for the failure diagnostic.")
    folder = Path(directory) if directory is not None else DIAGNOSTICS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    moment = now or datetime.now()
    stamp = moment.strftime("%Y%m%d-%H%M%S-%f")
    section_token = _safe_token(section, "section")
    code_token = _safe_token(code, "failure")
    stem = f"{stamp}_{section_token}_{code_token}_{uuid.uuid4().hex[:6]}"
    target = folder / f"{stem}.png"
    sidecar = folder / f"{stem}.json"
    regions = tuple(parse_region(name) for name in DEFAULT_MASKS)
    masked = mask_private(image, regions)
    encoded_ok, encoded = cv2.imencode(".png", masked)
    if not encoded_ok:
        raise RuntimeError("The failure diagnostic could not be encoded as PNG.")
    temporary_png = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
    temporary_json = sidecar.with_name(f".{sidecar.name}.{uuid.uuid4().hex}.tmp")
    metadata = {
        "schema": 1,
        "captured_at": moment.isoformat(timespec="seconds"),
        "section": str(section),
        "failure_code": str(code or ""),
        "error": str(error)[:1600],
        "resolution": [int(image.shape[1]), int(image.shape[0])],
        "masks": list(DEFAULT_MASKS),
        "screenshot": target.name,
    }
    if details is not None:
        # Keep the sidecar JSON-safe even when a caller supplies values such
        # as numpy integers from a recognizer; a details bug must not prevent
        # the masked screenshot from being written.
        try:
            metadata["details"] = json.loads(
                json.dumps(details, ensure_ascii=False, default=str))
        except Exception as exc:
            metadata["details_error"] = f"{type(exc).__name__}: {exc}"
    try:
        encoded.tofile(str(temporary_png))
        os.replace(temporary_png, target)
        with temporary_json.open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(metadata, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_json, sidecar)
    finally:
        for temporary in (temporary_png, temporary_json):
            if temporary.exists():
                temporary.unlink()
    return _display_path(target)
