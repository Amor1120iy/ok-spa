<img src="icons/icon.png" width="148" alt="ok-spa icon">

# ok-spa

[中文](README.md)

Unofficial desktop automation assistant for *Silver Palace* (work in progress).

This repository was initialized from the official [ok-script-app](https://github.com/ok-oldking/ok-script-app) template and runs on [ok-script](https://github.com/ok-oldking/ok-script) `3.0.23` with a Qt desktop UI. It is currently a skeleton plus one verification task, not a complete daily assistant.

## What Works Now

- **Screen Text Scan (ScreenReadTask)**: runs OCR (bundled onnxocr / PP-OCRv6) on a relative region of the current frame and reports task info:
  - `Recognized Count`: number of text boxes;
  - `Recognized Text`: list of strings;
  - `Recognized Lines`: text, coordinates, size, confidence;
  - optional annotated screenshot saved to `screenshots/`.
- Region settings `Left` / `Top` / `Right` / `Bottom` are 0–1 ratios with range checks and `Left < Right`, `Top < Bottom` validation.
- Qt UI, Debug logs, English/Chinese i18n, and unit tests (including real OCR on `tests/images/main.png`).

## Not Done Yet

- No real game flows (login, dailies, combat, ...); template demo tasks were removed.
- `src/config.py` has no game executable or window class, so choose the game window from the visible-window list at launch.
- WGC/BitBlt capture and background input are not yet verified on *Silver Palace*.
- The project name is `ok-spa`, and the app icon is derived from the official *Silver Palace* app artwork (see [`icons/README.md`](icons/README.md)). Resolution limits, packaging/release, MirrorChyan, and auto-update are not wired up yet: the repository is <https://github.com/yiboTvT/ok-spa>, and the template `pyappify.yml`, `build.yml`, and MirrorChyan workflows were removed until release channels are settled.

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

- Choose the game window in the GUI and run **Screen Text Scan**.
- Screenshots: `screenshots/` (cleared at launch); logs: `logs/ok-script.log`.
- Normal entry: `.\.venv\Scripts\python.exe main.py`; `web_main*.py` are desktop compatibility aliases for ok-script 3.

## Test

```powershell
.\.venv\Scripts\python.exe run_tests.py
# or a single test file
.\.venv\Scripts\python.exe -m unittest tests.TestMain -v
```

Tests load the onnxocr models (a few seconds on first run) and need no game window.

## Docs

- [docs/en/index.md](docs/en/index.md): overview and layout
- [docs/en/getting-started.md](docs/en/getting-started.md): install, run, test
- [docs/en/configuration.md](docs/en/configuration.md): `src/config.py`
- [docs/en/tasks.md](docs/en/tasks.md): task implementation, tests, i18n

## License and Credits

Copyright (C) 2026 yiboTvT

This project is open source under the **GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later)**; see [LICENSE](LICENSE).

Underlying dependencies include ok-script (Apache-2.0 with a Commons Clause addition), onnxocr-ppocrv6, ok-pyside-minimal, and others; follow their licenses when using or redistributing. The app icon is derived from the official *Silver Palace* app icon; the game artwork remains with 乐元素 / Elementa Games and its respective rights holders and is not covered by this project's AGPL license (see [`icons/README.md`](icons/README.md)).

- [ok-script](https://github.com/ok-oldking/ok-script)
- [ok-script-app](https://github.com/ok-oldking/ok-script-app)
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR)
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)
