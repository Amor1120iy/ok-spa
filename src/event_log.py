"""Small, local event timeline independent of verbose framework and MCP logs."""

import json
import threading
from datetime import datetime
from logging import LogRecord, INFO
from logging.handlers import RotatingFileHandler
from pathlib import Path

EVENT_FILE = Path('logs/ok-spa-events.jsonl')
MAX_BYTES = 512 * 1024
_lock = threading.Lock()


def record_event(source, event, *, image=None):
    """Keep diagnostics best-effort; never include OCR output or absolute paths."""
    entry = {'time': datetime.now().astimezone().isoformat(timespec='seconds'),
             'source': source, 'event': event}
    if image:
        entry['image'] = Path(image).name
    line = json.dumps(entry, ensure_ascii=False)
    with _lock:
        try:
            EVENT_FILE.parent.mkdir(parents=True, exist_ok=True)
            handler = RotatingFileHandler(EVENT_FILE, maxBytes=MAX_BYTES, backupCount=3, encoding='utf-8')
            try:
                handler.emit(LogRecord('ok-spa', INFO, '', 0, line, (), None))
            finally:
                handler.close()
        except OSError:
            # A locked file or read-only installation must not stop a task.
            return
