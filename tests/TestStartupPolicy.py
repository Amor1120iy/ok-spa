import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from ok.util.config import Config

from src.startup_policy import GAME_AUTOSTART_KEY, disable_auto_start_game


class TestStartupPolicy(unittest.TestCase):
    def test_app_open_never_auto_starts_game(self):
        with tempfile.TemporaryDirectory() as folder:
            options = Config('Basic Options', {GAME_AUTOSTART_KEY: True}, folder=folder)
            app = SimpleNamespace(
                global_config=SimpleNamespace(get_config=lambda option: options)
            )

            disable_auto_start_game(app)

            self.assertFalse(options[GAME_AUTOSTART_KEY])
            saved = json.loads((Path(folder) / 'Basic Options.json').read_text(encoding='utf-8'))
            self.assertFalse(saved[GAME_AUTOSTART_KEY])


if __name__ == '__main__':
    unittest.main()
