import ok
from src.config import config
from src.shortcut_policy import disable_auto_shortcuts
from src.startup_policy import disable_auto_start_game
from src.update_mirror import install_update_mirror, install_update_mirror_ui

if __name__ == '__main__':
    config = config
    ok = ok.OK(config)
    disable_auto_shortcuts(ok)
    disable_auto_start_game(ok)
    install_update_mirror()
    install_update_mirror_ui()
    from src.template_groups_ui import install_template_groups
    install_template_groups()
    ok.start()
