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

- Because `src/config.py` does not yet contain the game executable or window class, pick the game window from the visible-window list in the GUI.
- Start **Screen Text Scan** from the task list to inspect recognized text for the current frame.
- Task screenshots go to `screenshots/` (cleared on each launch); Debug logs are written to `logs/ok-script.log`.

## 4. Run Tests

```powershell
.\.venv\Scripts\python.exe run_tests.py
# or a specific test file
.\.venv\Scripts\python.exe -m unittest tests.TestMain -v
```

`run_tests.ps1` does the same; if PowerShell execution policy blocks `.ps1` scripts, use `.\.venv\Scripts\python.exe run_tests.py`. If you activated the venv yourself, `python run_tests.py` also works.

Tests initialize onnxocr on CPU/OpenVINO and run real OCR on `tests/images/main.png`; the first run takes a few seconds to load models. No game window is needed.

## 5. Preview Docs (Optional)

```powershell
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ -r requirements-docs.txt
.\.venv\Scripts\python.exe -m mkdocs serve
```

Open `http://127.0.0.1:8000/`; strict build check: `.\.venv\Scripts\python.exe -m mkdocs build --strict`.

## 6. Next

- Fill in the game executable/window class per [App configuration](configuration.md).
- Add new tasks and tests per [Task development](tasks.md).
- Packaging, MirrorChyan and auto-update are not wired up yet. Only test and docs workflows are kept for now. The repository <https://github.com/yiboTvT/ok-spa> is set up; configure release after channels are confirmed.
