<img src="icons/icon.png" width="148" alt="ok-spa icon">

# ok-spa

**Desktop automation for *Silver Palace* on Windows**

[Docs](https://yibotvt.github.io/ok-spa/en/) · [简体中文](README.md) · [Latest release](https://github.com/yiboTvT/ok-spa/releases/latest)

Built on ok-script 3, ok-spa turns repetitive in-game actions into tasks you can pause and control. It runs locally, recognizes the screen, and operates the game with mouse and keyboard input.

> **Before you start:** Automation may violate the game's terms of service and lead to account penalties. Some tasks claim rewards or spend in-game currency and travel passes, so review their settings first. The project is still under active development. Tasks are mainly verified with offline screenshots and simulated input, not yet with complete real-game sessions for every feature.

## What it can do

**Daily chores and resources**

- **Daily Automation**: Starts from the main screen and currently chains only ordinary City Estate income. It previews without claiming by default and saves a report for each run.
- **City Estate Income**: Reads the forecast, balance, and cooldown for ordinary income. It previews by default; after checking the readings, you can enable claiming.
- **Coffee Workshop**: Start it inside the service screen. Daily, Fast, and Peak modes automatically handle preparation, minigames, settlement, and rewards. It never buys or refills stamina.
- **Redvine Card Game**: Start it inside the activity screen. It reads your hand and handles plays, discards, in-game shop trades, and retries. Rewards are skipped by default and no 5 travel passes are spent. It never selects "Redvine's End".

**Background assistance**

- **Combat Assistance**: Auto Battle, Auto Resolve, and Auto Dodge. Enable Simplified Combat and Offensive Assist in the game first. ok-spa does not move the character, pathfind, or cast active skills.
- **Auto Login**: Clicks `CLICK TO START` on the login title screen.
- **Auto Skip Story**: Recognizes the skip button and confirms "Skip Story". Enabling it skips story content.
- **Auto Collect Clues**: Clicks each currently visible clue on the collection screen, supporting multiple icon appearances for the same clue without assuming a fixed number of clues.

All tasks target Simplified Chinese game UI and a visible, foreground 16:9 window. Background trigger tasks are enabled by default; turn off any you do not need on the Tasks page.

## Download and get started

1. Download the latest Windows installer or full archive from [Releases](https://github.com/yiboTvT/ok-spa/releases/latest).
2. Run the installer, or extract the full archive completely before launching. Release packages include the required runtime.
3. Launch and log in to the game, then open ok-spa. Opening the app neither launches the game nor takes over the foreground.
4. Follow the [Quick Start](https://yibotvt.github.io/ok-spa/en/getting-started/) to check settings and run your first task. Start with a read-only preview or a feature that is off by default.

Take a few minutes to read [Tasks at a Glance](https://yibotvt.github.io/ok-spa/en/tasks/) before using automation. It explains when each task acts, what it can consume, and when it stops.

## Documentation

- [Quick Start](https://yibotvt.github.io/ok-spa/en/getting-started/): installation, first run, shortcuts, and stopping
- [Settings and App Configuration](https://yibotvt.github.io/ok-spa/en/configuration/): game path, aspect ratio, template groups, and update mirrors
- [Tasks at a Glance](https://yibotvt.github.io/ok-spa/en/tasks/): every task, its defaults, and risks
- [Daily Automation](https://yibotvt.github.io/ok-spa/en/daily/) · [City Estate Income](https://yibotvt.github.io/ok-spa/en/estate/) · [Coffee Workshop](https://yibotvt.github.io/ok-spa/en/coffee/) · [Redvine Card Game](https://yibotvt.github.io/ok-spa/en/cardgame/)
- [Development and Release](https://yibotvt.github.io/ok-spa/en/development/): source setup, tests, template calibration, MCP debugging, and releases

Chinese documentation is at [简体中文](https://yibotvt.github.io/ok-spa/). Sources live under [`docs/`](docs/).

## Run from source

Python 3.12 is required.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt --no-deps
.\.venv\Scripts\python.exe main_debug.py
```

Checks for tests, translations, and documentation:

```powershell
.\.venv\Scripts\python.exe run_tests.py
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

`tools/check.py` runs these together. See [Development and Release](docs/development.md) and [`AGENTS.md`](AGENTS.md) for details.

## License and credits

ok-spa is licensed under the **GNU Affero General Public License v3.0 or later**. See [`LICENSE`](LICENSE).

Thanks to the projects and contributors that made this possible:

- [ok-script](https://github.com/ok-oldking/ok-script): automation framework and task runtime.
- [ok-script-app](https://github.com/ok-oldking/ok-script-app): project template and desktop app foundation.
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR): text recognition support.
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets): desktop controls and themes.
- [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto): reference logic, strategies, and assets for Coffee Workshop and Redvine Card Game, MIT licensed.
- [SilverPalaceQuickLaunch](https://github.com/WGecy/SilverPalaceQuickLaunch): reference implementation for the quick-launch handshake, MIT licensed.

Third-party sources and original licenses are kept under [`third_party/`](third_party/). App icons and game artwork are not covered by this project's AGPL license; see [`icons/README.md`](icons/README.md) for their rights information.
