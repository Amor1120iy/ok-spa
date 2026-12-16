"""Project-level shortcut policy for ok-spa.

ok-script 3 automatically creates Desktop/Start Menu shortcuts on startup
according to the two "Create * Shortcut" switches in Basic Options. Its
generated shortcut can carry the wrong interpreter/icon (for example
"ok-spa (Admin)"), while ok-spa manages its own shortcuts with
``tools/create_shortcut.ps1``. Force both switches off before ``OK.start()``
so an old config file or a "reset to defaults" action cannot silently turn
the automatic shortcut creation back on.
"""

from ok.util.GlobalConfig import (
    CREATE_DESKTOP_SHORTCUT,
    CREATE_START_MENU_SHORTCUT,
    basic_options,
)


def disable_auto_shortcuts(app) -> None:
    """Disable ok-script's automatic shortcut creation and persist the change."""
    options = app.global_config.get_config(basic_options)
    options[CREATE_DESKTOP_SHORTCUT] = False
    options[CREATE_START_MENU_SHORTCUT] = False
