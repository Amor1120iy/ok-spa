"""Preserve the failed OCR frame without asking the capture backend for another one."""
import time
from pathlib import Path

import cv2

from src.event_log import record_event

FOLDER = Path('logs/ocr-failures')
LIMIT = 20
_last = {}


def _failure(task, reason):
    source = type(task).__name__
    now = time.monotonic()
    if now - _last.get(source, -60) < 60:
        return
    _last[source] = now
    image = None
    try:
        frame = task.executor.nullable_frame()
        if frame is not None and task.config.get('Save Screenshot', True):
            ok, encoded = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if ok:
                FOLDER.mkdir(parents=True, exist_ok=True)
                path = FOLDER / f'ocr-{time.time_ns()}-{source}.jpg'
                path.write_bytes(encoded.tobytes())
                image = path
                for old in sorted(FOLDER.glob('ocr-*-*Task.jpg'), reverse=True)[LIMIT:]:
                    if old.parent.resolve() == FOLDER.resolve() and not old.is_symlink():
                        old.unlink(missing_ok=True)
    except Exception:
        record_event(source, 'snapshot_error')
    record_event(source, reason, image=image)


def read_text(task, *args, expect_text=False, **kwargs):
    try:
        boxes = task.ocr(*args, **kwargs)
    except Exception:
        _failure(task, 'ocr_error')
        raise
    if expect_text and not boxes:
        _failure(task, 'no_text')
    return boxes
