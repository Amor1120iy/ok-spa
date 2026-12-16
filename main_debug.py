import ok
from src.config import config
from src.shortcut_policy import disable_auto_shortcuts
from src.startup_policy import disable_auto_start_game

if __name__ == '__main__':
    config = config
    config['debug'] = True
    ok = ok.OK(config)
    disable_auto_shortcuts(ok)
    disable_auto_start_game(ok)
    from src.template_groups_ui import install_template_groups
    install_template_groups()
    ok.start()
