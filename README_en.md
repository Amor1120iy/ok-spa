<img src="icons/icon.png" width="148" alt="ok-spa icon">

# ok-spa — Silver Palace Automation Assistant (SilverPalace)

[中文](README.md)

> 📦 **This project is archived and no longer maintained (2026-12-17)**: there will be no further feature updates, and issues and PRs are closed. A more complete community alternative is **[Els00Qan/ok-sp](https://github.com/Els00Qan/ok-sp)**, covering daily automation, trials, detective orders, combat assist and mini-games — please use it instead. Existing releases remain available for download, and published code stays under AGPL-3.0-or-later.

Unofficial desktop automation assistant for *Silver Palace* (work in progress).

**[Download for Windows](https://github.com/yiboTvT/ok-spa/releases/latest) · QQ group: 517389818**

Extract the entire Global full ZIP and run the launcher. Toggle Auto Battle, Auto Resolve and Auto Dodge under **Tasks → Triggers → Combat Assist**; the top-level **Auto Login**, **Auto Skip Story** and **Auto Collect Clues** triggers are enabled by default: Auto Login clicks the screen when the login screen is detected, Auto Skip Story clicks the story's top-right Skip button when its icon is detected, and Auto Collect Clues clicks only clue markers inside a detected clue-collection screen.

Press **F9** by default to start, pause or resume. **Ctrl+Alt+F8** stops scheduling and clears one-time tasks while preserving trigger switches. Combat Assist skips input when the game loses focus. **Opening the app shows only ok-spa's own window: it neither starts the game nor brings it forward.** The framework's launch-game-on-app-start setting is forced off and saved at every start. The top-right ok-spa switch, F9, auto-start and trigger task switches never start the game or switch windows by themselves; only starting an on-demand task from the task list brings the game to the foreground.
MCP defaults to off in release packages and on in development.

This repository was initialized from the official [ok-script-app](https://github.com/ok-oldking/ok-script-app) template and runs on [ok-script](https://github.com/ok-oldking/ok-script) `3.0.23` with a Qt desktop UI. It currently provides the foundation (resolution constraints, development MCP, pyappify packaging and GitHub Releases auto-update) plus ten business tasks; it is not yet a complete daily assistant.

## What Works Now

- **Auto Battle (AutoBattleTask, trigger task)**: works with the in-game simplified combat combos, with **no path-following and no WASD input**. With **Auto Lock** off by default, lock an enemy in-game first: the task holds the left mouse button only after it detects both the simplified-combat HUD and the confirmed locked reticle. The reticle must also pass a grayscale high-pass correlation in addition to the bright-bar shape score, so bright objects during exploration or story scenes do not trigger an attack. The `Lock Loss Grace (s)` setting defaults to 1.5 seconds (0–10); a brief reticle dropout during combos or prompt animations keeps the hold, and detecting the reticle again refreshes the window without pressing left a second time. Losing the combat HUD releases left immediately without grace; focus loss, no frame, pause, disable or destroy also release the button. Turn **Auto Lock** on to let real-frame templates spot the small lockable icon and press the lock button once (middle mouse by default, without repeating inside the cooldown); the left button is held for combat only after the HUD and locked reticle are confirmed. Auto Resolve and Auto Dodge recognise their keycap icons and serialise around an existing hold: release left, right-click to counter or press Shift to dodge, then hold left again immediately only if the combat HUD is still visible, starting a fresh lock-loss grace window, so the attack does not stop after one click. Simplified combat must be enabled in the game. 16:9 uses the smaller real-capture white lock bars, resolve/dodge keycaps and enemy dots; the 16:10 templates are retained only for compatibility and stretching them is not a real 16:9 sample.
- **Auto Resolve (AutoResolveTask, trigger task)**: polls continuously and uses a real-frame template for the right-button + "化解" icon prompt in the lower-middle combat band (no OCR text matching), right-clicks in the foreground when not cooling down, and clicks at the icon centre; with Auto Battle it releases the held left button, right-clicks, then immediately holds left again and starts a fresh lock-loss grace window. The default band excludes upper menus and the exit-training confirmation dialog, and legacy wide-region configs migrate automatically; search region, match threshold and click cooldown are configurable. Templates are banked by aspect ratio: 16:9 uses the real small-keycap capture and 16:10 templates remain for compatibility only.
- **Auto Dodge (AutoDodgeTask, trigger task)**: polls continuously and uses a real-frame template for the Shift keycap + "闪避" prompt in the lower-middle combat band, pressing Shift in the foreground when not cooling down; with Auto Battle it releases left, dodges, then immediately holds left again and starts a fresh lock-loss grace window. The default band excludes upper menus and the exit-training confirmation dialog, and legacy wide-region configs migrate automatically; key, key hold time, search region, match threshold and cooldown are configurable. Templates are banked by aspect ratio: 16:9 uses the real small-keycap capture and 16:10 templates remain for compatibility only.
- **Auto Login (AutoLoginTask, trigger task)**: after game launch it polls the frame continuously and uses template matching to detect the login screen title (template `login_title`, stored under `assets/templates/`). When the game is foreground and the cooldown has elapsed, it clicks the "CLICK TO START" prompt at the bottom of the screen to enter the game. `Match Threshold` (default 0.8) and `Click Cooldown (s)` (default 10 s) are configurable; it is enabled by default and is a top-level trigger task, not inside the Combat Assist branch.
- **Auto Skip Story (AutoSkipStoryTask, trigger task)**: it polls the frame continuously (every 0.15 s) and uses template matching to detect the story's top-right Skip button (templates `skip_button` / `skip_button_16x9`, stored under `assets/templates/`). When the game is foreground and the cooldown has elapsed, it clicks the button centre, then recognises and clicks the “跳过剧情” (Skip Story) button in the synopsis confirmation dialog (template `skip_story_confirm_button`). It moves the pointer away after clicking so hover highlighting cannot interfere with later recognition. `Match Threshold` (default 0.8) and `Click Cooldown (s)` (default 1 s) are configurable; it is enabled by default and is a top-level trigger task, not inside the Combat Assist branch.
- **Auto Collect Clues (AutoCollectCluesTask, trigger task)**: it polls the frame continuously and first requires the separate `线索收集界面` interface template to confirm that the clue-collection screen is actually open. Only in that frame does it search the whole frame for all visible clues. `线索`, `线索1` and `线索2` are three appearance samples of the same kind of clue icon, not a fixed set of exactly three: a screen may show 1–5 or more, so the task finds every instance and merges duplicate hits from different samples for the same icon. It clicks only when the game is foreground, the interface marker matches and at least one clue is visible; after each cooldown it prefers a visible clue that has not been handled recently, so an icon that is still fading out cannot block the others. It does not click in ordinary scenes without the interface marker. `Match Threshold` (default 0.8) and `Click Cooldown (s)` (default 1 s) are configurable; it is enabled by default and is a top-level trigger task, not inside the Combat Assist branch.
- Auto Battle, Auto Resolve and Auto Dodge each have an independent switch inside the collapsible **Tasks → Triggers → Combat Assist** branch; Auto Login, Auto Skip Story and Auto Collect Clues are top-level trigger tasks.
- **Daily Automation (AutoDailyTask, one-time task)**: started from the main screen, it chains the modules that can navigate, verify and return to the HUD by themselves. Today it includes **City Estate ordinary income**, sharing the estate OCR state machine and the fail-closed `configs/estate-guard.json` guard instead of keeping a second pending-action ledger. It inherits the read-only preview default; turn off `Read Only (No Claim)` to claim after checking live readings. It reports success only when the module succeeds, confirms a return to the main screen and leaves no unresolved guard. Every run atomically writes a JSON report under `reports/daily/`, keeping the latest 30. Coffee Workshop and Redvine Card Game need their screens opened manually, and sign-in/mail modules lack local templates, so they are not presented as wired into the daily flow. See [`docs/en/daily.md`](docs/en/daily.md).
- **City Estate Income (AutoEstateTask, one-time task)**: from the main screen it opens **City Trends → Estate → City Estate**, OCR-reads ordinary income (preview, rate, balance, cooldown) once, and by default only previews without claiming. Only after `Read Only (No Claim)` is turned off does it click 「当前可领取」, verify the balance change and cooldown, then return with Esc. Simplified Chinese UI and 16:9 only (calibrated on 1920×1080); it sends no input on another aspect or when the game is not foreground. Before claiming it writes the `configs/estate-guard.json` guard; an unconfirmed receipt blocks all input on the next run until the file is deleted after a manual balance check. See [`docs/en/estate.md`](docs/en/estate.md).
- **Coffee Workshop (AutoCoffeeTask, one-time task)**: enter the workshop in-game, then pick one of the `Mode` values **Daily / Fast / Peak** from the task list. It recognises menus, customer orders, shift progress, settlement and rewards, and controls the heat and foam mini-games when needed. Simplified Chinese UI and a foreground 16:9 window only; in every mode it **never buys or restores stamina** and stops after clicking Cancel on an insufficient-stamina or replenishment prompt. Space is released on abnormal exit too. See [`docs/en/coffee.md`](docs/en/coffee.md).
- **Redvine Card Game (AutoCardGameTask, one-time task)**: start it on the card-game screen; it recognises its own hand, suits and ranks, uses the upstream scoring strategy for plays, discards and in-run shop trades, retries losses within limits and switches characters and difficulties. It includes upstream v1.0.13's ten-card recognition, hand-counter and confidence checks, action validation, independent target-score verification, and shop display-price checks with settled-balance confirmation. Simplified Chinese UI and a foreground 16:9 window only; `Claim Rewards` is off by default (skip rewards and spend no 5 stamina). When on, each claim costs stamina; insufficient-stamina or replenishment prompts are cancelled only, and it **never selects 「红藤尽头」**. Progress lives under `configs/cardgame/`; stop the task and delete `state.json` and `character.json` to start over. See [`docs/en/cardgame.md`](docs/en/cardgame.md).
- **Template management and groups**: the native ok-script Templates page now has a group bar for creating, renaming and deleting groups and moving selected templates into or out of a group. Creating a group switches to it, so the next screenshots are filed straight into that group; this makes it easy to organise newly captured 16:9 frames by combat, login, story or another purpose. Groups live in the `ok_templates/template_groups.json` sidecar without changing COCO annotations or template images, and search combines with the active group filter. See [`docs/en/configuration.md`](docs/en/configuration.md#template-management-and-groups).
- Qt UI, Debug logs, English/Chinese i18n, and unit tests (including real OCR on `tests/images/main.png`).

## Foundation and Limitations

- Target window: `src/config.py` sets process `SilverPalaceClient-Win64-Shipping.exe` and window class `UnrealWindow`, locating the game window automatically at launch.
- Launching the game: explicitly launching the game, or starting an on-demand task that needs it, runs the built-in quick launcher (it reproduces the official launcher's shared-memory launch token, bypassing the launcher) instead of starting the game without a token, which exits after a few seconds. If the game cannot be found, set "Settings → Game Launch → Game Path"; see [`docs/en/configuration.md`](docs/en/configuration.md). A task-less start from opening the app or the top-right ok-spa switch neither launches nor brings the game forward. If the game process is still running in the background (for example the window was minimized and is no longer detected), an explicit game launch does not start a second copy; it restores and brings the existing game window to the front.
- Auto-start run switch: when a usable game window is first detected, or returns from minimized/off-screen, and the top-right ok-spa switch is paused, it presses Start automatically (same as clicking it). Controlled by "Settings → Game Launch → Auto Start When Game Window Is Ready", on by default. A manual pause is not undone while the window stays available.
- Game client area: at least 1280×720 for 16:9 or 1280×800 for 16:10. Offline recognition has been verified with real 2304×1296 16:9 captures, including 1080p/720p scales; 16:10 is retained for compatibility. Full in-game end-to-end operation is not verified yet.
- Input and capture: WGC background frame capture and foreground real input via `Pynput`/`PyDirect` are verified on the real game. `PostMessage`/`Genshin` window-message clicks do not work in *Silver Palace* (hover only). Only foreground clicking is configured: starting an on-demand task from the task list brings the game window to the foreground automatically, and the real mouse is used while operating; the top-right ok-spa run switch, F9 and auto-start only wake the executor and do not switch windows by themselves. Launch the app at normal (Medium/High) integrity.
- Development MCP: ok-script's built-in MCP is enabled by default in `src/config.py` (loopback `127.0.0.1` only; token and logs under `logs/mcp/`). Coding agents follow [`AGENTS.md`](AGENTS.md) and use `tools/mcp_call.py` for live screenshots/OCR probes and hot reloading; running tasks for players does not depend on MCP.
- Packaging and updates: `pyappify.yml` configures the Windows standalone package and the GitHub Releases update source; `.github/workflows/build.yml` runs tests, builds and publishes a Release on `v*` tags (`package_update: true`), and clients auto-update. Running from source never self-updates. The GitHub Mirror field lives on the App update card of the About page: set it to a mirror prefix (for example `https://gh-proxy.com/`) or a template containing `{url}` to download in-app updates through a GitHub mirror; leave it blank for a direct connection. Version listing still uses `api.github.com`. MirrorChyan is not enabled yet (no RID/upload token); its upload workflow is skipped until configured—see [`docs/en/development.md`](docs/en/development.md).
- Branding and icon: the name is `ok-spa`, and the icon is based on the supplied project artwork (see [`icons/README.md`](icons/README.md)).
- Not implemented yet: complete daily and combat flows; recognition for Auto Login, Auto Skip Story, Auto Collect Clues, Auto Battle, Auto Resolve and Auto Dodge is verified on annotated or real captures, but a full live game operation has not been completed. Estate, Coffee Workshop and Redvine Card Game currently have offline unit tests only and have not yet been verified end-to-end on the live current game version. Template demo tasks and the debugging tasks were removed.

## Install

Requires Windows 10/11 and Python 3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ --no-deps --upgrade -r requirements.txt
```

A local `.venv` is already prepared with the pinned dependencies. If pip stalls collecting metadata, use a mirror or resolve wheel URLs via the PyPI JSON API.

Commands below call the interpreter inside `.venv` directly, so activating the environment or running `Activate.ps1` is unnecessary (and avoids PowerShell execution-policy issues).

## Run

```powershell
.\.venv\Scripts\python.exe main_debug.py
```

- The game window is located automatically by process name; run the one-time task **Daily Automation**, **City Estate Income**, **Coffee Workshop** or **Redvine Card Game** in the GUI. On the Tasks page, select **Triggers**: **Auto Login**, **Auto Skip Story** and **Auto Collect Clues** are at the top level (enabled by default; they click when the login screen, the story Skip button or the clue-collection screen is detected; collecting clues requires both the interface marker and a clue icon), and expanding **Combat Assist** lets you toggle **Auto Battle**, **Auto Resolve** and **Auto Dodge** separately (all three are enabled by default and work while the game is foreground). Tasks that click or press keys use foreground real input via `Pynput`/`PyDirect`, so the game must be in the foreground while operating; do not start on-demand foreground tasks at the same time.
- Screenshots: `screenshots/` (cleared at launch); logs: `logs/ok-script.log`.
- Normal entry: `.\.venv\Scripts\python.exe main.py`; `web_main*.py` are desktop compatibility aliases for ok-script 3.
- Development MCP: the GUI listens on `127.0.0.1:8765` by default (port and token in `logs/mcp/connections/`). Examples: `.\.venv\Scripts\python.exe tools\mcp_call.py tasks`, `… call screenshot`, `'{"source": "(self.width, self.height)"}' | … call run_code -`, `… wait <run_id>`. Rules and safety notes: [`AGENTS.md`](AGENTS.md) and [`docs/en/development.md`](docs/en/development.md).
- ok-spa never creates or updates shortcuts automatically: `src/shortcut_policy.py` forces ok-script's two shortcut switches off and writes them back to the config on every launch, so no `ok-spa (Admin)` shortcut is generated. Create or refresh the shortcuts manually with `powershell -NoProfile -ExecutionPolicy Bypass -File tools\create_shortcut.ps1`.

## Test

```powershell
.\.venv\Scripts\python.exe run_tests.py
# or a single test file
.\.venv\Scripts\python.exe -m unittest tests.TestMain -v
```

Tests load the onnxocr models (a few seconds on first run) and need no game window.

One-shot checks (unit tests + i18n + strict docs build): `.\.venv\Scripts\python.exe tools\check.py`.

## Docs

- [docs/en/index.md](docs/en/index.md): overview and layout
- [docs/en/getting-started.md](docs/en/getting-started.md): install, run, test
- [docs/en/configuration.md](docs/en/configuration.md): `src/config.py`
- [docs/en/tasks.md](docs/en/tasks.md): task implementation, tests, i18n
- [docs/en/daily.md](docs/en/daily.md): Daily Automation scope, success conditions, guard and reports
- [docs/en/estate.md](docs/en/estate.md): City Estate income flow, safety guard, and limits
- [docs/en/coffee.md](docs/en/coffee.md): Coffee Workshop modes, behaviour, and limits
- [docs/en/cardgame.md](docs/en/cardgame.md): Redvine Card Game settings, strategy, and saved progress
- [docs/en/development.md](docs/en/development.md): MCP workflow, packaging/release and auto-update

## Credits

- [ok-script](https://github.com/ok-oldking/ok-script): automation framework.
- [ok-script-app](https://github.com/ok-oldking/ok-script-app): project template and desktop-app foundation.
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR): OCR text recognition support.
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets): desktop UI widgets and theming.
- [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto): source and reference for the Coffee Workshop and Redvine Card Game task logic, strategies, on-screen recognition and assets.
- [SilverPalaceQuickLaunch](https://github.com/WGecy/SilverPalaceQuickLaunch): research and implementation reference for the launcher-free quick-launch handshake.

Thanks to everyone who reported issues, shared suggestions and contributed game samples.

## Open Source License

Copyright (C) 2026 yiboTvT

This project is open source under the **GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later)**; see [LICENSE](LICENSE).

Underlying dependencies include ok-script (Apache-2.0 with a Commons Clause addition), onnxocr-ppocrv6, ok-pyside-minimal, and others; follow their licenses when using or redistributing. The app icon is based on the supplied project artwork; the game artwork remains with 乐元素 / Elementa Games and its respective rights holders and is not covered by this project's AGPL license (see [`icons/README.md`](icons/README.md)).

Upstream code, assets and their original licenses referenced or ported by this project are preserved under `third_party/`:

- [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto) (MIT): Coffee Workshop and Redvine Card Game task logic, strategies and recognition assets; see [`third_party/silverpalace-auto/LICENSE`](third_party/silverpalace-auto/LICENSE).
- [SilverPalaceQuickLaunch](https://github.com/WGecy/SilverPalaceQuickLaunch) (MIT): launcher-free quick-launch handshake reference; see [`third_party/SilverPalaceQuickLaunch/LICENSE`](third_party/SilverPalaceQuickLaunch/LICENSE).
