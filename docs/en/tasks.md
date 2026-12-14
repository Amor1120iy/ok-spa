# Task Development

The only business task currently in the repo is `ScreenReadTask` in `src/tasks/ScreenReadTask.py`.

## Screen Text Scan (ScreenReadTask)

### Settings

| Key | Default | Meaning |
| --- | --- | --- |
| `Left` | `0.0` | Relative X (0-1) of the OCR region's top-left corner |
| `Top` | `0.0` | Relative Y (0-1) of the OCR region's top-left corner |
| `Right` | `1.0` | Relative X (0-1) of the OCR region's bottom-right corner |
| `Bottom` | `1.0` | Relative Y (0-1) of the OCR region's bottom-right corner |
| `Save Screenshot` | `True` | Save an annotated screenshot into `screenshots/` |

All coordinates are ratios of the current frame size, independent of window resolution. Validation rules:

- Values must be numbers in `0..1` (booleans and strings are rejected).
- `Left < Right` and `Top < Bottom`; otherwise the region is empty/inverted and is rejected.
- Validation runs both on UI edits and when loading an existing user config.

### Behavior

1. Reads the current frame (captured by the framework via WGC / BitBlt).
2. Runs `self.ocr(left, top, right, bottom, threshold=0.2, log=True)` over the region.
3. Writes results into task info visible in the UI:
   - `Recognized Count`: number of text boxes;
   - `Recognized Text`: list of recognized strings;
   - `Recognized Lines`: one line per box with text, top-left coordinates, size, confidence.
4. Logs a summary (or "No text recognized in the selected region.") via `log_info(..., notify=True)`.
5. If `Save Screenshot` is true, calls `self.screenshot('screenread', show_box=True)`, saving `screenshots/screenread_original.png` and `screenread_boxed.png` asynchronously (timestamped to avoid collisions).

### Tests

`TestScreenReadTask` in `tests/TestMain.py` uses the framework's `TaskTestCase` to check:

- default config;
- valid values, out-of-range/wrong-type values, inverted and empty regions;
- real OCR on the bottom-right region of `tests/images/main.png`, asserting non-zero count and the text "商城".

Tests set `Save Screenshot` to `False` to avoid async file side effects. See [Quick start](getting-started.md) for commands.

## Adding a Task

1. Create a module under `src/tasks/` subclassing `src.tasks.MyBaseTask.MyBaseTask`.
2. In `__init__`, set `self.name`, `self.description`, `self.default_config`, `self.config_description`; override `validate_config` / `config_type` when needed.
3. Implement `run()` using framework APIs: `self.ocr()`, `self.find_one()`, `self.find_feature()`, `self.info_set()`, `self.log_info(..., notify=True)`, `self.sleep()`, `self.click()`.
4. Register it in `src/config.py` under `onetime_tasks` (or `trigger_tasks`).
5. Add tests under `tests/` and update translations.

## Translations (i18n)

- Source catalogs: `i18n/zh_CN/LC_MESSAGES/ok.po` and `i18n/en_US/LC_MESSAGES/ok.po`; compiled `.mo` files are loaded by gettext at runtime.
- Append msgid/msgstr pairs to both `.po` files for new task names, descriptions, and setting help text.
- Recompile `.mo` (requires `polib` in the dev environment):

```powershell
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ polib
.\.venv\Scripts\python.exe -c "from ok.core.translation import convert_to_mo_files; convert_to_mo_files()"
```

- For English entries whose msgid contains spaces, the framework also emits space-stripped alias entries.

## Caveats

- `require_bg=True` and the default input/capture priority come from the template and are not yet verified on *Silver Palace*. Adjust after real-device testing if background capture or clicks do not work.
- Unconfirmed game facts are marked in `src/config.py` as comments/notes; do not fill process names or assets by guesswork.
