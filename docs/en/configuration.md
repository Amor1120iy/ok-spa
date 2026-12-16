# App Configuration

Application configuration lives in `src/config.py`.

## UI and Basics

- `gui_title`: window title, now fixed as `ok-spa`.
- `gui_icon`: window icon, using `icons/icon.png` / `icons/icon.ico` (based on the supplied project artwork; see `icons/README.md`).
- Source builds: run `tools/create_shortcut.ps1` after changing icons. The shortcut and window share a taskbar ID; re-pin stale shortcuts. The app does not create or update shortcuts automatically on launch; `src/shortcut_policy.py` forces the related switches off on every start.
- `config_folder`: user config directory, default `configs/`.
- `screenshots_folder`: task screenshots directory, default `screenshots/`, cleared at launch.
- `version`: `dev` in source; on a release tag `build.yml` injects the version derived from the tag and passes it to pyappify.
- `my_app`: global singleton `src.globals.Globals`.
- `links.default`: About-page links (GitHub repository, share page, FAQ).
- `global_configs`: registers the "Game Launch" global option (`game_launch_option` in `src/quick_launch.py`). `Game Path` accepts the full path to `SilverPalaceClient-Win64-Shipping.exe`, the game root folder, `SilverPalaceClient.exe`, or `SilverPalaceLauncherCN.exe`. When empty, the app searches the current process, the registry, and default install folders, and also honors the `SILVER_PALACE_GAME_PATH` environment variable. `Auto Start When Game Window Is Ready` in the same section (on by default) controls whether the ok-spa run switch is pressed automatically.

## Launching the Game

- Launching `SilverPalaceClient-Win64-Shipping.exe` directly is rejected by the game's own launch-token check, and the process exits within a few seconds. `src/quick_launch.py` reproduces the handshake of [SilverPalaceQuickLaunch](https://github.com/WGecy/SilverPalaceQuickLaunch): it creates an 0x800-byte shared-memory section named `SilverPalace_<random id>`, writes an AES-CBC encrypted launch-token JSON payload into it, and starts the game with `SilverPalace -Key=<encrypted section name>`. The section stays alive until the game process exits.
- Opening the app never starts the game or brings it to the foreground. On every launch `src/startup_policy.py` saves ok-script's launch-game-on-app-start option as `False`, so an old configuration cannot launch or foreground the game when the project opens. Opening the app, pressing the top-right ok-spa switch, F9 or an automatic executor resume are task-less starts and skip both quick launch and window restoration.
- Only an explicit game launch, or an on-demand task that needs the game, uses this quick launcher when the game is not connected yet. An already connected task start does not launch a duplicate process; a `child_session` device still uses ok-script's original flow.
- Before an explicit game launch, the app checks for a running game process: if `SilverPalaceClient-Win64-Shipping.exe` is already in the background it does not start a second copy, but restores and brings the existing window to the front (also when the window handle was lost because the game was minimized). If restoring fails (for example, the old process is exiting and its window is already destroyed), the app waits up to 20 seconds: it restores the window as soon as one becomes available, launches a fresh instance as soon as the process is confirmed gone, and keeps waiting without starting a duplicate while the process is still alive without a window.
- If `Game Path` is invalid or auto-discovery fails, the app reports the error instead of silently launching without a token. Fill in "Settings → Game Launch → Game Path" and retry.

## Auto-Starting ok-spa

- ok-script pauses the executor when the game window is minimized or moved off screen, but never resumes it when the window returns. `src/auto_start.py` checks the window tracker's `hwnd` and `pos_valid` once a second: when a usable game window is first detected, or returns after being minimized/off-screen, and the executor is paused without an exclusive MCP run or an in-progress start, it calls the same `StartController.start()` as the top-right run switch.
- This is controlled by "Settings → Game Launch → Auto Start When Game Window Is Ready" (on by default, stored in `configs/Game Launch.json`). When off, starting is manual only. Turning it back on while a usable window is already available and the executor is paused starts immediately.
- Only the window becoming available triggers auto-start: a manual pause is not undone by the next timer tick while the window stays available; minimize and restore to auto-resume, or toggle the setting off and on. It never competes with an exclusive MCP run or an unfinished start.

## OCR

```python
'ocr': {
    'lib': 'onnxocr',
    'auto_simplify': True,
    'params': {'use_openvino': True},
}
```

- Uses ok-script's bundled onnxocr (PP-OCRv6 small Chinese/English models) shipped with the `onnxocr-ppocrv6` package; no extra model download.
- `use_openvino=True` runs on CPU via OpenVINO with cache in `cache/openvino`; the framework falls back if unavailable.

## Template Matching

```python
'template_matching': {
    'template_folder': os.path.join('assets', 'templates'),
    'default_horizontal_variance': 0.002,
    'default_vertical_variance': 0.002,
    'default_threshold': 0.8,
}
```

- Template matching is provided by ok-script's `FeatureSet`; `template_folder` points at the repository's `assets/` template directory, which ships with the packaged release.
- Auto Login uses the `login_title` template (`assets/templates/login_title_1920x1080_735_428.png`), exported after annotating the real login screenshot `ok_templates/0.png` (1920×1080); the detection box is `735,428,422,137`. After capturing a new login screenshot, annotate it with `ok_templates/run.py` and re-export via `FeatureSet.generate_templates`.
- Auto Skip Story banks templates by aspect ratio. The current 16:9 annotation in `ok_templates/11.png` marks the story Skip button at `2164,64,87,61` and exports `assets/templates/skip_button_16x9_2304x1296_2164_64.png`; the historical 16:10 `skip_button` (`ok_templates/5.png`, `2158,56,102,84`, 2304×1440) remains available. Both are searched only around their annotated location, preferring the bank for the current aspect ratio rather than matching an unconstrained frame.
- Auto Collect Clues uses four independent annotations from `ok_templates/6.png`: `线索收集界面` (`1742,172,218,66`) identifies the screen, and `线索` (`668,1012,108,94`), `线索1` (`1068,1138,134,98`) and `线索2` (`1188,390,116,80`) are three appearance samples of the same kind of clue icon, not a fixed set of exactly three clickable clues. `generate_templates` exports them and only those four PNGs are installed into `assets/templates/`, leaving existing templates unchanged. The task requires the interface marker to match before it searches the whole same frame for every visible clue and merges duplicate hits from different samples for one icon; the actual number visible at a time may be 1, 3, 5 or any other count.
- `default_threshold` is the framework default; the Auto Login, Auto Skip Story and Auto Collect Clues tasks each have their own `Match Threshold` setting that overrides it.
- Auto Login still has only the annotated 1920×1080 16:9 sample and needs calibration at other resolutions. Story Skip, combat prompts and the locked reticle are now banked by aspect ratio: their 16:9 features come from real 2304×1296 annotations and cover native 1080p and 720p. The old 16:10 bank is retained only for the historical forms; stretching it is not a substitute for a new sample.

## Template Management and Groups

The group bar on the Templates page (`ok_templates/`) comes from this project's `src/template_groups.py` and `src/template_groups_ui.py`. It is installed into ok-script's Templates page when `main.py`, `main_debug.py`, `web_main.py` or `web_main_debug.py` starts, without modifying the installed `ok` package.

The group bar follows ok-script's language setting: the Simplified Chinese UI shows the Chinese labels and tooltips below, while every other language falls back to the English source text. ok-script bundles Qt translations only for its own sources, so this project ships the Simplified Chinese catalog for the added group bar inside `src/template_groups_ui.py`.

- **Create a group**: choose "New Group" and enter a 1–40 character name without control characters. The page switches to the new group immediately; any template captured with the Templates page screenshot button from then on is assigned to that group. Switch the group combo back to collect into an earlier group.
- **File existing templates**: select one or more templates, choose "Assign Selected", then pick an existing group or "Ungrouped". A template belongs to at most one group; moving it again removes the old membership.
- **Rename, delete and filter**: use "Rename" and "Delete Group" to manage the current group. Renaming preserves members and the active filter; deleting a group only removes the filing and never deletes template images or COCO annotations. With a group selected, both the list and search are limited to that group; deleting a listed template image also removes its sidecar reference.
- **Storage**: the group sidecar is `ok_templates/template_groups.json`, shaped as `{"version": 1, "groups": {"Group name": ["image filename", ...]}}` and written atomically as UTF-8. Template images and `coco_annotations.json` keep ok-script's native format, and exported templates do not depend on this sidecar. Keep the JSON when moving, deleting or backing up `ok_templates/`.
- **Current baseline**: capture, annotate and re-export new templates from real 16:9 frames; templates exported from old 16:10 material are not 16:9 samples merely by stretching.

## Windows Target

```python
'windows': {
    'exe': ['SilverPalaceClient-Win64-Shipping.exe'],
    'hwnd_class': 'UnrealWindow',
    'interaction': ['Pynput', 'PyDirect'],
    'capture_method': ['WGC', 'BitBlt_RenderFull', 'BitBlt'],
}
```

- `exe` now contains the confirmed PC client process name `SilverPalaceClient-Win64-Shipping.exe` (the game process started by the launcher). ok-script locates its visible window automatically, so manual window selection is unnecessary; clear the list in settings to pick a window manually again.
- The measured window class is `UnrealWindow`, the title is `'SilverPalace  '` (two trailing spaces), and the client area is `2304x1440` borderless fullscreen. `hwnd_class: 'UnrealWindow'` together with `exe` identifies the window; `title` is left out to avoid breaking on title whitespace or version changes. Note: without `hwnd_class`, ok-script 3.0.23 calls psutil for every visible top-level window; a leftover window owned by an exited process then floods the log every 0.2 s with `get_exe_by_hwnd ... NoSuchProcess` errors. Setting `hwnd_class` avoids that flood.
- `interaction` is the input priority list and keeps only the two foreground real-input methods, `Pynput` and `PyDirect`; its first entry, `Pynput`, is the default. Real-game testing shows that this game does not accept window-message clicks: `PostMessage` / `Genshin` style `WM_LBUTTONDOWN/UP` messages only darken a hovered list row and never change the selected item or the right-hand details; they also have no effect while the game is already foreground, so they are no longer listed. `Pynput` and `PyDirect` use real mouse input when the game is foreground, and both selected list rows successfully in testing. With the `Pynput` default, the game window is brought to the foreground and the real mouse is moved/used, so it occupies the foreground and mouse while clicking.
- `capture_method` is the capture priority list; `WGC` is tried first to capture the target window, falling back to `BitBlt_RenderFull` and then `BitBlt`. `WGC` has been verified on the real *Silver Palace* window (2304x1440, consecutive frames change). If WGC is unavailable and the fallback BitBlt path is used, it may return stale frames while the game is covered by other windows, so it must not be treated as a live frame. Note: the calling process must not run at a lower integrity level than the game: Low-IL processes are refused by Windows (WGC returns `E_ACCESSDENIED (0x80070005)`). Start the app at normal (Medium/High) integrity.
- Keys such as `require_bg`, `check_hdr`, and `force_no_hdr` are not read by ok-script 3.0.23 and have been removed from the configuration.

- Background clicking is not enabled and `child_session` is not configured; clicking always uses foreground real input.

## Other Targets and Resolution

- Only the Windows desktop target is configured: there is no `adb` key and no `browser` key in `config`, so no MuMu or other emulator device appears at startup and no adb connection is attempted. Do not write `'adb': {}` either: ok-script's `DeviceManager` treats `adb is None` as ADB disabled, while an empty dict counts as ADB enabled — it then probes installed MuMu emulators, retries `adb_connect 127.0.0.1:16384` and shows "MuMuPlayer not connected" in the UI.
- `resolution_modes` checks the startup frame with a 1% ratio tolerance: at least 1280×720 for 16:9 or 1280×800 for 16:10. Offline recognition has been verified on real 2304×1296 16:9 captures, including downscales to 1920×1080 and 1280×720; 16:10 remains for compatibility. A full in-game end-to-end run of these tasks is still pending.
- **F9** starts, pauses or resumes by default and can be changed in Settings. **Ctrl+Alt+F8** cancels startup or pauses scheduling and clears one-time tasks, preserving trigger switches. Use `stop_task` during exclusive MCP runs.
- Opening the app shows only its own window: it never launches, restores or foregrounds the game, and the framework's launch-game-on-app-start option is forced off and saved at every start. Only after an on-demand task is started successfully from the task list is the game window brought to the foreground (even when the app is in front), launching the game first if needed. The top-right ok-spa run switch, F9, auto-start and trigger task on/off switches do not switch windows by themselves; a trigger switch only starts or stops background polling, which acts when the game is in the foreground.
- Auto Login, Auto Skip Story, Auto Collect Clues, Auto Resolve and Auto Dodge check focus before detection and again before input. They skip actions when paused or when focus is lost or unknown, then scan again when the game regains focus. Auto Collect Clues searches for clues only after the interface marker matches, and always clicks the centre of a visible clue template, never a fixed coordinate. Auto Battle performs no path-following and presses no movement keys; with `Auto Lock=False` by default, it holds the left mouse button only after you lock a target manually and both the simplified-combat HUD and the confirmed locked reticle are detected. The HUD gate correlates grayscale high-pass features against real-capture anchors at fixed positions: 16:9 requires both the right-hand combat legend and the static left part of the bottom player status strip (both thresholds 0.65), while legacy 16:10 checks only its old right-hand legend. Exploration, story, login or menu screens without the anchors release left immediately, do not press the lock key and do not get the reticle-loss grace. In addition to the bright white-bar shape score (default 0.72), the locked reticle must pass grayscale high-pass contour correlation (threshold 0.60) within ±8 pixels of the same candidate, preventing bright scenery or props from triggering on shape alone. Vision features are banked by frame aspect ratio: 16:9 uses the smaller real-capture white lock bars, resolve/dodge keycaps and enemy dot, while 16:10 keeps the historical templates. Before edge/normalised correlation, both banks apply a `σ=0.5` Gaussian pre-blur to suppress compression noise and then a `σ=1.5` Gaussian high-pass, mapping results back to the source frame. The 16:9 pending-target dots are exported from real frames such as 10 and 7; candidates are still checked for peak brightness, neutral grayscale colour, bright area, maximum extent and fill ratio, filtering orange HUD buttons, text, scenery highlights and the locked reticle. On a hit it presses `Lock Button` once (middle by default) and holds left only after the lock and the HUD are confirmed. While the HUD stays visible, a briefly disappearing locked reticle keeps the hold and refreshes `Lock Loss Grace (s)` (1.5 seconds by default, 0–10 configurable). Losing the HUD releases left immediately without grace; release also occurs when the reticle has been gone longer than that grace, no frame is available, focus is lost, or the task is paused, disabled or destroyed. Both prompt detectors select the template bank for the frame's aspect ratio, clip and scale the combat band, convert to grayscale and apply a Gaussian high-pass before correlating — the right-button + resolve icon and the Shift keycap + dodge icon each match only their own shape, with no OCR text. Both banks pre-blur by `σ=0.5` and high-pass by `σ=1.5`; the real 16:9 bank uses smaller keycap templates, while the historical 16:10 bank keeps its old template sizes. By default matching is restricted to the lower-middle combat band `Left=0.42, Top=0.62, Right=0.58, Bottom=0.76`, avoiding upper menus and the emblem on the exit confirmation dialog. A legacy wide region `(0.2, 0.25, 0.8, 0.8)` saved in old configs is migrated to the new default band when the task runs; other custom regions are left unchanged. `src/combat_input.py` coordinates the tasks: a prompt releases the held left button, performs the right-click or dodge, then rechecks foreground, response state and the HUD on the current frame; only if the HUD is still visible does it resume holding left immediately afterwards (including after an exception) and start a fresh lock-loss grace window. Otherwise the button stays released. Search regions, match thresholds, cooldowns and lock settings are configurable.
- When the game window disappears, a background monitor refreshes the binding with exponential backoff, up to one retry every 30 seconds. It never launches the game, overrides a user pause, or interferes with an exclusive MCP run.

## Task Registration

```python
'onetime_tasks': [
    ['src.tasks.AutoDailyTask', 'AutoDailyTask'],        # on-demand foreground task: Daily Automation (City Estate for now)
    ['src.tasks.AutoEstateTask', 'AutoEstateTask'],
    ['src.tasks.AutoCardGameTask', 'AutoCardGameTask'],  # on-demand foreground task: Redvine Card Game (no reward claims by default)
    ['src.tasks.AutoCoffeeTask', 'AutoCoffeeTask'],      # on-demand foreground task: Coffee Workshop (Daily mode by default)
],
'trigger_tasks': [
    ['src.tasks.AutoLoginTask', 'AutoLoginTask'],      # trigger: click the screen when the login screen is detected
    ['src.tasks.AutoSkipStoryTask', 'AutoSkipStoryTask'],  # trigger: click the story Skip button when its icon is detected
    ['src.tasks.AutoCollectCluesTask', 'AutoCollectCluesTask'],  # trigger: click visible clues inside the clue-collection screen
    ['src.tasks.AutoResolveTask', 'AutoResolveTask'],  # resident trigger: right-click on the resolve prompt
    ['src.tasks.AutoDodgeTask', 'AutoDodgeTask'],      # resident trigger: press Shift on the dodge prompt
],
```

`AutoDailyTask` is an on-demand foreground task that currently runs only City Estate ordinary income, sharing its guard and settings; success also requires a confirmed return to the main screen and no unresolved guard (see [Daily Automation](daily.md)). `AutoEstateTask` is a one-time task that previews estate income read-only by default. `AutoCoffeeTask` and `AutoCardGameTask` are also on-demand foreground tasks and must not be started together (see [Coffee Workshop](coffee.md) and [Redvine Card Game](cardgame.md)). Tasks under `trigger_tasks` are resident `TriggerTask`s that poll when enabled (see [Task development](tasks.md)). `AutoLoginTask`, `AutoSkipStoryTask` and `AutoCollectCluesTask` are enabled by default and set no `trigger_branch`, so they appear at the top level of the Triggers list; `AutoResolveTask` and `AutoDodgeTask` are enabled by default and both set `trigger_branch = "Combat Assist"`, placing each row and its own switch in that branch of the Triggers list. Expanding or collapsing the branch does not change the switches.

## Development MCP

```python
'mcp': {
    'enabled': True,
    'port': 8765,
    'artifact_directory': 'logs/mcp',
    'retention_days': 7,
}
```

- This is ok-script's built-in local development/debug interface. It listens on `127.0.0.1` only, and the connection info (url, pid, token) is written to `logs/mcp/connections/<pid>-<port>.json`; `logs/` is never committed. Regular players do not need it.
- Following the repository-root [`AGENTS.md`](https://github.com/yiboTvT/ok-spa/blob/main/AGENTS.md), coding agents use `tools/mcp_call.py` over MCP for screenshots, OCR/state probes, hot reloading tasks and test runs; details and safety notes are in [Development and Release](development.md).
- While enabled, the running GUI exposes one local MCP port; set `enabled` to `False` and restart to turn it off. Tests/CI use `TaskTestCase` and never start MCP automatically.

## Packaging, Releases and Auto-Update

- `pyappify.yml`: Windows standalone installer config (`uac: true`, `main.py`, `--no-deps`, `use_pythonw`, `show_add_defender`); currently only the **GitHub Releases** update source is enabled.
- `.github/workflows/build.yml`: pushing a `v*` tag installs the pinned dependencies on `windows-latest`, runs tests, builds with `pyappify-action` (`package_update: true`) and publishes the assets to GitHub Releases; `APP_VERSION` is the tag without the leading `v`.
- Auto-update reads `pyappify-package.json` / `app.json` inside the packaged app plus the update index/full and delta packages in the Release; **running from source or `main_debug.py` never self-updates**.
- GitHub mirror: fill in the GitHub Mirror field on the App update card of the About page (a mirror prefix such as `https://gh-proxy.com/`, or a full template containing `{url}`) and in-app update downloads (index, delta and full packages) go through that mirror; leave it blank to use GitHub directly. The field sits right below the version check/download buttons and above the changelog, and is stored in `configs/update_mirror.json` rather than as a Settings entry. Version listing still queries `api.github.com` (mirrors generally do not proxy the API); the latest-index fallback used when the API is unavailable is also rewritten. If the mirror does not support HTTP Range requests, pyappify falls back to downloading the full package. This applies to in-app updates only (not the standalone `ok-spa-updater.cmd` script) and takes effect on the next download without a restart; the `OK_SPA_UPDATE_MIRROR` environment variable overrides it (set to `direct` to turn it off). A mirror is a third-party service: its availability and the integrity of the files it serves are its responsibility.
- MirrorChyan is not enabled yet: there is no resource ID or upload credential, so `pyappify.yml` has no mirrorchyan source and the related upload workflow is skipped unless `vars.MIRRORCHYAN_RID` is configured. See `docs/development.md` for enabling it later.

## Not Configured Yet

- Community links.
- MirrorChyan resource ID and upload token (`vars.MIRRORCHYAN_RID` / `secrets.MirrorChyanUploadToken`).
