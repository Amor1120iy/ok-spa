<img src="icons/icon.png" width="148" alt="ok-spa icon">

# ok-spa — Silver Palace Automation Assistant (SilverPalace)

[中文](README.md)

Unofficial desktop automation assistant for *Silver Palace* (work in progress).

**[Download for Windows](https://github.com/yiboTvT/ok-spa/releases/latest) · QQ group: 517389818**

> 🤝 **[Looking for co-maintainers](https://github.com/yiboTvT/ok-spa/issues/1)**
>
> Help keep ok-spa working across game updates. You can improve Python tasks, refine image recognition, or troubleshoot Windows issues. Start with a small fix or take on a module. Tell us what you’d like to tackle in the issue above.

Extract the entire Global full ZIP and run the launcher. Toggle Auto Resolve and Auto Dodge under **Tasks → Triggers → Combat Assist**.

Press **F9** by default to start, pause or resume. **Ctrl+Alt+F8** stops scheduling and clears one-time tasks while preserving trigger switches. Combat Assist skips input when the game loses focus.
MCP defaults to off in release packages and on in development.

This repository was initialized from the official [ok-script-app](https://github.com/ok-oldking/ok-script-app) template and runs on [ok-script](https://github.com/ok-oldking/ok-script) `3.0.23` with a Qt desktop UI. It currently provides the foundation (resolution constraints, development MCP, pyappify packaging and GitHub Releases auto-update) plus three business tasks; it is not yet a complete daily assistant.

## What Works Now

- **Screen Text Scan (ScreenReadTask)**: runs OCR (bundled onnxocr / PP-OCRv6) on a relative region of the current frame and reports task info:
  - `Recognized Count`: number of text boxes;
  - `Recognized Text`: list of strings;
  - `Recognized Lines`: text, coordinates, size, confidence;
  - optional annotated screenshot saved to `screenshots/`.
- Region settings `Left` / `Top` / `Right` / `Bottom` are 0–1 ratios with range checks and `Left < Right`, `Top < Bottom` validation.
- **Auto Resolve (AutoResolveTask, trigger task)**: polls the frame continuously and right-clicks automatically when OCR detects the enemy-attack "化解" prompt, provided the game is foreground and the cooldown has elapsed (`Pynput` foreground real input). Prompt texts (`化解` / `Resolve` by default), detection region, OCR threshold, and click cooldown are configurable per task.
- **Auto Dodge (AutoDodgeTask, trigger task)**: polls the frame continuously and presses Shift automatically when OCR detects the "闪避" dodge prompt (a Shift key icon above the text), provided the game is foreground and the cooldown has elapsed. Prompt texts (`闪避` / `Dodge` by default), key, key hold time, detection region, OCR threshold, and cooldown are configurable.
- Auto Resolve and Auto Dodge each have an independent switch inside the collapsible **Tasks → Triggers → Combat Assist** branch.
- Qt UI, Debug logs, English/Chinese i18n, and unit tests (including real OCR on `tests/images/main.png`).

## Foundation and Limitations

- Target window: `src/config.py` sets process `SilverPalaceClient-Win64-Shipping.exe` and window class `UnrealWindow`, locating the game window automatically at launch.
- Game client area: at least 1280×720 for 16:9 or 1280×800 for 16:10. Tested in-game at 2304×1440. Only startup size validation has been tested for 16:9.
- Input and capture: WGC background frame capture and foreground real input via `Pynput`/`PyDirect` are verified on the real game. `PostMessage`/`Genshin` window-message clicks do not work in *Silver Palace* (hover only). Only foreground clicking is configured: the game is brought to the foreground and uses the real mouse while operating. Launch the app at normal (Medium/High) integrity.
- Development MCP: ok-script's built-in MCP is enabled by default in `src/config.py` (loopback `127.0.0.1` only; token and logs under `logs/mcp/`). Coding agents follow [`AGENTS.md`](AGENTS.md) and use `tools/mcp_call.py` for live screenshots/OCR probes and hot reloading; running tasks for players does not depend on MCP.
- Packaging and updates: `pyappify.yml` configures the Windows standalone package and the GitHub Releases update source; `.github/workflows/build.yml` runs tests, builds and publishes a Release on `v*` tags (`package_update: true`), and clients auto-update. Running from source never self-updates. MirrorChyan is not enabled yet (no RID/upload token); its upload workflow is skipped until configured—see [`docs/en/development.md`](docs/en/development.md).
- Branding and icon: the name is `ok-spa`, and the icon is based on the supplied project artwork (see [`icons/README.md`](icons/README.md)).
- Not implemented yet: real game flows (login, dailies, combat, ...); template demo tasks were removed.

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

- The game window is located automatically by process name; run **Screen Text Scan** in the GUI. On the Tasks page, select **Triggers** and expand **Combat Assist** to toggle **Auto Resolve** and **Auto Dodge** separately (both are enabled by default and work while the game is foreground). Tasks that click or press keys use foreground real input via `Pynput`/`PyDirect`, so the game must be in the foreground while operating.
- Screenshots: `screenshots/` (cleared at launch); logs: `logs/ok-script.log`.
- Normal entry: `.\.venv\Scripts\python.exe main.py`; `web_main*.py` are desktop compatibility aliases for ok-script 3.
- Development MCP: the GUI listens on `127.0.0.1:8765` by default (port and token in `logs/mcp/connections/`). Examples: `.\.venv\Scripts\python.exe tools\mcp_call.py tasks`, `… call screenshot`, `'{"source": "(self.width, self.height)"}' | … call run_code -`, `… wait <run_id>`. Rules and safety notes: [`AGENTS.md`](AGENTS.md) and [`docs/en/development.md`](docs/en/development.md).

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
- [docs/en/development.md](docs/en/development.md): MCP workflow, packaging/release and auto-update

## License and Credits

Copyright (C) 2026 yiboTvT

This project is open source under the **GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later)**; see [LICENSE](LICENSE).

Underlying dependencies include ok-script (Apache-2.0 with a Commons Clause addition), onnxocr-ppocrv6, ok-pyside-minimal, and others; follow their licenses when using or redistributing. The app icon is based on the supplied project artwork; the game artwork remains with 乐元素 / Elementa Games and its respective rights holders and is not covered by this project's AGPL license (see [`icons/README.md`](icons/README.md)).

- [ok-script](https://github.com/ok-oldking/ok-script)
- [ok-script-app](https://github.com/ok-oldking/ok-script-app)
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR)
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)
