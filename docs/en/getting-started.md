# Quick Start

## 1. Requirements

- Windows 10 / 11
- Python 3.12 (commands below use `.venv\Scripts\python.exe` directly; activating the venv is unnecessary)
- The target game runs as a desktop window; no emulator or Android tooling is required

## 2. Install Dependencies

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ --no-deps --upgrade -r requirements.txt
```

Notes:

- `requirements.txt` pins ok-script 3.0.23 and all transitive dependencies; install with `--no-deps` to avoid re-resolving.
- If pip stalls while collecting metadata, use a PyPI mirror or resolve wheel URLs through the PyPI JSON API and install offline.
- OpenVINO is optional; OCR also runs on CPU.

## 3. Start Debug Mode

```powershell
.\.venv\Scripts\python.exe main_debug.py
```

- `src/config.py` already presets the game executable `SilverPalaceClient-Win64-Shipping.exe`, so the app finds its window automatically; clear the `exe` list in settings to pick a window manually.
- Start **City Estate Income** from the task list to preview the current estate income (read-only by default, no claim); **Coffee Workshop** offers Daily, Fast and Peak modes (start it after entering the in-game workshop; see [Coffee Workshop](coffee.md)); **Redvine Card Game** starts on the card-game screen (skips rewards by default; see [Redvine Card Game](cardgame.md)). These foreground tasks occupy the real mouse and must not be started together.
- Task screenshots go to `screenshots/` (cleared on each launch); debug logs are written to `logs/ok-script.log`. Connection recovery events go to `logs/ok-spa-events.jsonl`; OCR failure frames go to `logs/ocr-failures/`, capped at 20 images with a one-minute rate limit. Structured diagnostics for every task go to `logs/ok-spa-diagnostics.jsonl`: task enable/disable and one-time run results, why each trigger poll returned (not foreground, cooldown, no frame, prompt not found, and so on), key state transitions, input calls, and template/OCR match counts. Repeated high-frequency reasons are rate-limited and report a `suppressed` count. The file rotates at 1 MB with two backups; it never records OCR or typed text, screenshots, or absolute paths, and a logging failure never interrupts a task.
- Create Desktop/Start Menu shortcuts manually with `powershell -NoProfile -ExecutionPolicy Bypass -File tools\create_shortcut.ps1`. They target the base Python runtime's `pythonw.exe` and load the venv packages through `tools\run_ok_spa.pyw`, instead of running `.venv\Scripts\pythonw.exe` directly: workspace files carry a Low integrity label, which would start the app at Low integrity and make WGC fail with `E_ACCESSDENIED` while real mouse input is blocked by the system. The app never creates or updates shortcuts automatically on launch (ok-script's two shortcut switches are forced off on every start).

## 4. Run Tests

```powershell
.\.venv\Scripts\python.exe run_tests.py
# or a specific test file
.\.venv\Scripts\python.exe -m unittest tests.TestMain -v
# unit tests + i18n check + strict docs build in one go
.\.venv\Scripts\python.exe tools\check.py
```

`run_tests.ps1` does the same; if PowerShell execution policy blocks `.ps1` scripts, use `.\.venv\Scripts\python.exe run_tests.py`. If you activated the venv yourself, `python run_tests.py` also works.

Tests initialize onnxocr on CPU/OpenVINO and run real OCR on `tests/images/main.png`; the first run takes a few seconds to load models. No game window is needed.

The development MCP server is enabled by default in the GUI (loopback only). After launching the app, `.\.venv\Scripts\python.exe tools\mcp_call.py tasks` lists registered tasks and `call run_code` / `wait` can be used for probes; see [Development and Release](development.md).

## 5. Preview Docs (Optional)

```powershell
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ -r requirements-docs.txt
.\.venv\Scripts\python.exe -m mkdocs serve
```

Open `http://127.0.0.1:8000/`; strict build check: `.\.venv\Scripts\python.exe -m mkdocs build --strict`.

## 6. Next

- Launch the app from a normal-integrity (Medium/High) desktop session: WGC capture on the real game is verified; window-message clicks do not work in this game, so only foreground real input via `Pynput`/`PyDirect` is configured; the game is brought to the foreground and uses the real mouse while operating. See [App configuration](configuration.md) for details.
- Add new tasks and tests per [Task development](tasks.md).
- To release, push a `v*` tag; `build.yml` packages the app and publishes it to GitHub Releases, and clients auto-update from the GitHub source in `pyappify.yml`. MirrorChyan requires a separate resource ID and upload token; see [Development and Release](development.md).
