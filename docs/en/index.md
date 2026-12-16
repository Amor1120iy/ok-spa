# ok-spa

[中文](../index.md)

**[Download for Windows](https://github.com/yiboTvT/ok-spa/releases/latest) · QQ group: 517389818**

MCP defaults to off in releases and on in development.

ok-spa is a desktop automation assistant project for *Silver Palace*, initialized from the official [ok-script-app](https://github.com/ok-oldking/ok-script-app) template and built on [ok-script](https://github.com/ok-oldking/ok-script) 3.0.23 with a Qt desktop UI.

The project is at an early stage: a basic framework and ten tasks are implemented: **City Estate Income**, **Coffee Workshop**, **Redvine Card Game**, **Auto Login**, **Auto Skip Story**, **Auto Collect Clues**, **Auto Battle**, **Auto Resolve**, **Auto Dodge**, and **Audio Warning**.

## Status

- Game client area: at least 1280×720 for 16:9 or 1280×800 for 16:10. Start, pause or resume with **F9** by default. Stop with **Ctrl+Alt+F8**.
- Development MCP is enabled by default. GitHub Actions packages the app using `pyappify.yml`, with updates from GitHub Releases. MirrorChyan workflows are skipped until configured.
- `AutoResolveTask` (Auto Resolve) is registered as a trigger task: it polls the central region, recognises the right-button + resolve icon with real-frame keycap templates (no OCR), and right-clicks when the game is foreground and the cooldown has elapsed; search region, match threshold and cooldown are configurable.
- `AutoDodgeTask` (Auto Dodge) is registered as a trigger task: it polls the central region, recognises the Shift keycap + dodge icon with a real-frame template, and presses Shift when the game is foreground and the cooldown has elapsed; search region, match threshold, key, key hold time and cooldown are configurable.
- `AutoBattleTask` (Auto Battle) is registered as a trigger task: no path-following and no movement keys; with `Auto Lock=False` by default it holds left only after you lock a target manually and both the simplified-combat HUD and the confirmed locked reticle are detected, with an additional grayscale high-pass shape check on the reticle. With `Auto Lock` on it spots the lockable icon with real-frame templates, presses the lock button once, and starts holding left only after the HUD and lock are confirmed. It keeps the hold and refreshes a `Lock Loss Grace (s)` window (1.5 seconds by default) when the reticle briefly disappears, but releases immediately when the HUD disappears, the grace expires, focus is lost or the task pauses. After a resolve or dodge action it holds left again only if the HUD is still visible, starting a fresh grace window without pressing the button twice.
- `AutoLoginTask` (Auto Login) is registered as a trigger task: after game launch it polls the frame continuously, matches the login screen title (`assets/templates/login_title_1920x1080_735_428.png`) and clicks the "CLICK TO START" prompt at the bottom of the screen while the game is foreground and the cooldown has elapsed (enabled by default, top-level trigger task).
- `AutoSkipStoryTask` (Auto Skip Story) is registered as a trigger task: it polls the frame continuously, matches the story's top-right Skip button (`assets/templates/skip_button_2304x1440_2158_56.png`), and clicks the button centre while the game is foreground and the cooldown has elapsed; it is enabled by default at the top level of the Triggers list, with configurable match threshold and click cooldown.
- `AutoCollectCluesTask` (Auto Collect Clues) is registered as a trigger task: each frame first matches the separate `线索收集界面` interface template, and only after a hit searches the whole same frame for every visible clue. `线索`, `线索1` and `线索2` are three appearance samples of the same kind of clue icon, with 1–5 or more visible on a screen; the task merges duplicate hits from different samples for one icon and does not cap the number of clues. When the game is foreground, the interface matches and at least one clue is visible, it clicks; after each cooldown it prefers a visible clue that has not been handled recently or whose retry window has elapsed. It does not click in ordinary scenes without the interface marker. It is enabled by default at the top level of the Triggers list, with configurable match threshold and click cooldown.
- `AudioWarningTask` (Audio Warning) is registered as a disabled-by-default trigger task: WASAPI process loopback captures only the game process audio, which is matched against 25 yellow-attack-warning recordings with shift-tolerant correlation; hits only write logs/status and send no input. Capture and matching are adapted from ok-nte (GPL-3.0); see [Tasks](tasks.md).
- One-time task `AutoEstateTask` (City Estate Income) is registered. It defaults to a read-only preview, recognizes on a 1920×1080 16:9 reference, sends no input on other aspects, and writes a guard file before claiming; see [City Estate Income](estate.md).
- One-time task `AutoCoffeeTask` (Coffee Workshop) is registered with `Daily`, `Fast` and `Peak` modes. It supports only the Simplified Chinese UI and a foreground 16:9 window and never buys or restores stamina; see [Coffee Workshop](coffee.md).
- One-time task `AutoCardGameTask` (Redvine Card Game) is registered. It reads its own hand and progresses with a scoring strategy; `Claim Rewards` is off by default and it never selects Redvine's End; see [Redvine Card Game](cardgame.md).
- Auto Battle, Auto Resolve, Auto Dodge and Audio Warning appear under the collapsible **Tasks → Triggers → Combat Assist** branch, each with its own switch; Auto Login, Auto Skip Story and Auto Collect Clues sit at the top level of the Triggers list.
- Development uses ok-script's built-in MCP: the GUI listens on `127.0.0.1:8765` by default. See [Development and Release](development.md) and the repository `AGENTS.md`; running tasks for players does not depend on MCP.
- Unit tests cover default config and region/parameter validation, plus real OCR on `tests/images/main.png` ("商城"), `tests/images/resolve_prompt.png` (matching「化解」and triggering a right-click), `tests/images/dodge_prompt.png` (matching「闪避」and pressing Shift), `tests/images/login_screen.png` (template matching the login screen title), and `tests/images/skip_story_screen.png` (template matching the story Skip button, still matching after downscaling to 1280×800). `tests/TestAutoCollectCluesTask.py` additionally verifies the interface-marker gate, clicking one clue or all five visible clues one at a time, deduplicating cross-template hits, preferring other clues while a clicked icon lingers, resetting memory after leaving the screen, no click without a visible clue, focus protection, three distinct clues found in `ok_templates/6.png` at native and 1280×800 sizes, correct counts on synthetic real-icon frames with one or five clues, and all six negative frames `0.png` through `5.png` being rejected.
- Complete real game flows (dailies, dungeons, etc.) are not implemented yet; template matching now powers Auto Login, Auto Skip Story and Auto Collect Clues (all verified offline on annotated or real screenshots; live in-game clicks still need verification), estate, Coffee Workshop and Redvine Card Game still need live verification on the current game version, and Audio Warning is verified offline on four recordings only while remaining a log-only shadow mode. The PC client process `SilverPalaceClient-Win64-Shipping.exe`, window class `UnrealWindow`, and client area `2304x1440` are confirmed. The project name is `ok-spa`, and the app icon is based on the supplied project artwork.

## Layout

```text
main.py / main_debug.py       entry points (normal / Debug)
web_main*.py                  desktop compatibility aliases for ok-script 3
src/config.py                 app config (target, resolution, OCR, tasks, MCP, update source)
src/globals.py                global object
src/tasks/MyBaseTask.py       shared task base
src/tasks/GameTriggerTask.py  shared trigger-task base (switches do not change focus)
src/tasks/AutoResolveTask.py  trigger task: Auto Resolve
src/tasks/AutoDodgeTask.py    trigger task: Auto Dodge
src/tasks/AutoLoginTask.py    trigger task: Auto Login
src/tasks/AutoSkipStoryTask.py trigger task: Auto Skip Story
src/tasks/AutoCollectCluesTask.py trigger task: Auto Collect Clues
src/tasks/AudioWarningTask.py trigger task: Audio Warning (shadow mode)
src/tasks/AutoEstateTask.py   one-time task: City Estate Income
src/tasks/AutoCoffeeTask.py   one-time task: Coffee Workshop
src/tasks/AutoCardGameTask.py one-time task: Redvine Card Game
src/coffee/                   Coffee Workshop vision, state machine and ok-script adapter
src/cardgame/                 Redvine Card Game recognition, strategy, runner and adapter
assets/templates/             template-matching assets (Auto Login, story Skip, clue-collection screen and clue icon templates)
assets/coffee/                Coffee Workshop screen-recognition assets
assets/cardgame/              Redvine Card Game card-glyph templates
assets/audio/                 yellow attack warning audio templates
src/audio_warning.py          audio warning matcher and listener thread
src/audio_capture/            process audio loopback capture (adapted from ok-nte)
src/estate.py / estate_reader.py / estate_guard.py  estate state machine, OCR reader, claim guard
tests/TestMain.py             unit tests (with tests/images/)
i18n/                         English/Chinese translations (.po + compiled .mo)
docs/                         bilingual docs
mkdocs.yml                    docs site config
icons/                        app icons (based on the supplied project artwork)
tools/make_icon.py            script that builds icon.png / icon.ico from the source artwork
tools/mcp_call.py             local MCP client (development)
tools/check.py                one-shot checks (tests + i18n + strict docs build)
AGENTS.md                     development conventions for AI coding agents
pyappify.yml                  Windows standalone package and GitHub Releases update source
.github/workflows/            test, docs, packaging/release and MirrorChyan workflows
```

## Quick start

See [Quick start](getting-started.md), [App configuration](configuration.md), [Task development](tasks.md), [City Estate Income](estate.md), [Coffee Workshop](coffee.md), [Redvine Card Game](cardgame.md), and [Development and Release](development.md).

## Next steps

1. Real-game capture and OCR: `exe` is configured and WGC capture is verified on the real game (2304x1440, consecutive frames change); Auto Resolve and Auto Dodge now use real-frame keycap icon templates instead of OCR; OCR remains in use for estate value reading, and template matching also powers Auto Login, Auto Skip Story, Auto Collect Clues and combat target recognition (see [App configuration](configuration.md)).
2. Collect template assets and coordinate calibration from real screenshots, then implement concrete daily flows.
3. Input testing: `WGC` capture works; `PostMessage`-style window-message clicks do nothing in this game (hover only, no click), while foreground real input with `Pynput`/`PyDirect` works, so only those two foreground methods are kept, with `Pynput` as default. The project uses foreground clicking: the game is brought to the foreground and uses the real mouse while operating.
4. The repository is <https://github.com/yiboTvT/ok-spa>; packaging/release and GitHub Releases auto-update are configured and triggered by pushing a `v*` tag (running from source never self-updates). MirrorChyan awaits an RID and upload token—see [Development and Release](development.md) to enable it.

## License

This project is open source under the GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later); see `LICENSE` in the repository root. The app icon is based on the supplied project artwork; the game artwork remains with its respective rights holders and is not covered by the project's AGPL license. See `icons/README.md`.

## Credits

- [ok-script](https://github.com/ok-oldking/ok-script): automation framework.
- [ok-script-app](https://github.com/ok-oldking/ok-script-app): project template and desktop-app foundation.
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR): OCR text recognition support.
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets): desktop UI widgets and theming.
- [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto): source and reference for the Coffee Workshop and Redvine Card Game task logic, strategies, on-screen recognition and assets.
- [SilverPalaceQuickLaunch](https://github.com/WGecy/SilverPalaceQuickLaunch): research and implementation reference for the launcher-free quick-launch handshake.

Thanks to everyone who reported issues, shared suggestions and contributed game samples.
