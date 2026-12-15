import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src import event_log


class TestEventLog(unittest.TestCase):
    def test_image_basename_and_rotation(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'logs' / 'events.jsonl'
            with patch.object(event_log, 'EVENT_FILE', path), patch.object(event_log, 'MAX_BYTES', 180):
                for _ in range(8):
                    event_log.record_event('connection', 'lost')
                event_log.record_event('ScreenReadTask', 'no_text', image=Path(tmp) / '截图.png')
            self.assertEqual(len(list(path.parent.iterdir())), 4)
            last = json.loads(path.read_text(encoding='utf-8').splitlines()[-1])
            self.assertEqual(last['image'], '截图.png')
            self.assertEqual(last['event'], 'no_text')

    def test_unwritable_directory(self):
        with patch.object(Path, 'mkdir', side_effect=PermissionError):
            event_log.record_event('connection', 'lost')
