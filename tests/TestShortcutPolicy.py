import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from ok.util.config import Config
from ok.util.GlobalConfig import CREATE_DESKTOP_SHORTCUT, CREATE_START_MENU_SHORTCUT

from src.shortcut_policy import disable_auto_shortcuts


class TestShortcutPolicy(unittest.TestCase):
    def test_disable_auto_shortcuts_persists_false(self):
        with tempfile.TemporaryDirectory() as folder:
            options = Config(
                'Basic Options',
                {CREATE_DESKTOP_SHORTCUT: True, CREATE_START_MENU_SHORTCUT: True},
                folder=folder,
            )
            app = SimpleNamespace(
                global_config=SimpleNamespace(get_config=lambda option: options)
            )

            disable_auto_shortcuts(app)

            self.assertFalse(options[CREATE_DESKTOP_SHORTCUT])
            self.assertFalse(options[CREATE_START_MENU_SHORTCUT])
            saved = json.loads((Path(folder) / 'Basic Options.json').read_text(encoding='utf-8'))
            self.assertFalse(saved[CREATE_DESKTOP_SHORTCUT])
            self.assertFalse(saved[CREATE_START_MENU_SHORTCUT])


if __name__ == '__main__':
    unittest.main()
