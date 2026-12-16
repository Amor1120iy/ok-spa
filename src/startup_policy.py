"""Project startup policy for ok-spa.

Opening the app must only restore its own window. Starting the game and
switching focus belong to explicit foreground-task starts, so ignore the
framework's automatic game launch when the project has no task argument.
"""

from ok.util.GlobalConfig import basic_options


GAME_AUTOSTART_KEY = 'Auto Start Game When App Starts'


def disable_auto_start_game(app) -> None:
    """Persist the opt-out so an old config cannot auto-launch the game."""
    options = app.global_config.get_config(basic_options)
    options[GAME_AUTOSTART_KEY] = False
