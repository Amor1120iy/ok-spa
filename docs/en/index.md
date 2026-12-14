# ok-spa

[中文](../index.md)

**[Download for Windows](https://github.com/yiboTvT/ok-spa/releases/latest) · QQ group: 517389818**

MCP defaults to off in releases and on in development.

ok-spa is a desktop automation assistant project for *Silver Palace*, initialized from the official [ok-script-app](https://github.com/ok-oldking/ok-script-app) template and built on [ok-script](https://github.com/ok-oldking/ok-script) 3.0.23 with a Qt desktop UI.

The project is at an early stage: a basic framework and three tasks are implemented: **Screen Text Scan**, **Auto Resolve**, and **Auto Dodge**.

## Status

- Repository initialized from the official template; demo tasks and placeholder assets were removed. The project now includes a 16:10 resolution constraint (at least 1280x800), a development MCP enabled by default, and packaging/release via `pyappify.yml` + GitHub Actions with GitHub Releases auto-update. MirrorChyan is not enabled yet (no RID or upload token); its workflows are skipped until configured.
- `ScreenReadTask` (Screen Text Scan) is registered as a one-time task: it runs OCR on a relative region of the current frame and reports recognized text, count, coordinates, and confidence, with optional annotated screenshot saving.
- `AutoResolveTask` (Auto Resolve) is registered as a trigger task: it polls the frame continuously and right-clicks automatically when the enemy-attack "化解" prompt is detected while the game is foreground (with cooldown, configurable region, prompt texts, and confidence).
- `AutoDodgeTask` (Auto Dodge) is registered as a trigger task: it polls the frame continuously and presses Shift automatically when the enemy-attack "闪避" prompt is detected while the game is foreground (with cooldown, configurable region, prompt texts, key, key hold time, and confidence).
- Auto Resolve and Auto Dodge appear under the collapsible **Tasks → Triggers → Combat Assist** branch, each with its own switch.
- Development uses ok-script's built-in MCP: the GUI listens on `127.0.0.1:8765` by default. See [Development and Release](development.md) and the repository `AGENTS.md`; running tasks for players does not depend on MCP.
- Unit tests cover default config and region/parameter validation, plus real OCR on `tests/images/main.png` ("商城"), `tests/images/resolve_prompt.png` (matching「化解」and triggering a right-click), and `tests/images/dodge_prompt.png` (matching「闪避」and pressing Shift).
- Real game flows (login, dailies, dungeons, template matching, etc.) are not implemented yet. The PC client process `SilverPalaceClient-Win64-Shipping.exe`, window class `UnrealWindow`, and client area `2304x1440` are confirmed. The project name is `ok-spa`, and the app icon is derived from the official *Silver Palace* app artwork.

## Layout

```text
main.py / main_debug.py       entry points (normal / Debug)
web_main*.py                  desktop compatibility aliases for ok-script 3
src/config.py                 app config (target, resolution, OCR, tasks, MCP, update source)
src/globals.py                global object
src/tasks/MyBaseTask.py       shared task base
src/tasks/ScreenReadTask.py   first task: Screen Text Scan
src/tasks/AutoResolveTask.py  trigger task: Auto Resolve
src/tasks/AutoDodgeTask.py    trigger task: Auto Dodge
tests/TestMain.py             unit tests (with tests/images/)
i18n/                         English/Chinese translations (.po + compiled .mo)
docs/                         bilingual docs
mkdocs.yml                    docs site config
icons/                        app icons (derived from the official Silver Palace app artwork)
tools/make_icon.py            script that builds icon.png / icon.ico from the source artwork
tools/mcp_call.py             local MCP client (development)
tools/check.py                one-shot checks (tests + i18n + strict docs build)
AGENTS.md                     development conventions for AI coding agents
pyappify.yml                  Windows standalone package and GitHub Releases update source
.github/workflows/            test, docs, packaging/release and MirrorChyan workflows
```

## Quick start

See [Quick start](getting-started.md), [App configuration](configuration.md), [Task development](tasks.md), and [Development and Release](development.md).

## Next steps

1. Real-game capture and OCR: `exe` is configured and WGC capture is verified on the real game (2304x1440, consecutive frames change); next, validate the OCR regions with the first ScreenReadTask (see [App configuration](configuration.md)).
2. Collect template assets and coordinate calibration from real screenshots, then implement concrete daily flows.
3. Input testing: `WGC` capture works; `PostMessage`-style window-message clicks do nothing in this game (hover only, no click), while foreground real input with `Pynput`/`PyDirect` works, so only those two foreground methods are kept, with `Pynput` as default. The project uses foreground clicking: the game is brought to the foreground and uses the real mouse while operating.
4. The repository is <https://github.com/yiboTvT/ok-spa>; packaging/release and GitHub Releases auto-update are configured and triggered by pushing a `v*` tag (running from source never self-updates). MirrorChyan awaits an RID and upload token—see [Development and Release](development.md) to enable it.

## License

This project is open source under the GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later); see `LICENSE` in the repository root. The app icon is derived from the official *Silver Palace* app icon; the game artwork remains with its respective rights holders and is not covered by the project's AGPL license. See `icons/README.md`.

## Credits

- [ok-script](https://github.com/ok-oldking/ok-script)
- [ok-script-app](https://github.com/ok-oldking/ok-script-app)
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR)
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)
