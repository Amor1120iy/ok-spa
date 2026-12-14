# Task Development

The repo currently contains three business tasks: the one-time `ScreenReadTask` (Screen Text Scan) and two trigger tasks, `AutoResolveTask` (Auto Resolve) and `AutoDodgeTask` (Auto Dodge). Both combat trigger tasks set `group_name = "Combat Assist"`, which adds a "Combat Assist" group tab on the Tasks page; each task has its own row and enable switch inside that group.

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

`TestOkSpaTasks` in `tests/TestMain.py` uses the framework's `TaskTestCase` to check:

- default config;
- valid values, out-of-range/wrong-type values, inverted and empty regions;
- real OCR on the bottom-right region of `tests/images/main.png`, asserting non-zero count and the text "商城".

Tests set `Save Screenshot` to `False` to avoid async file side effects. See [Quick start](getting-started.md) for commands.

## Auto Resolve (AutoResolveTask, trigger task)

`src/tasks/AutoResolveTask.py` subclasses `TriggerTask` and polls the current frame continuously; when the slow-motion "化解" (Resolve) prompt appears during an enemy attack, it right-clicks.

### Settings

| Key | Default | Meaning |
| --- | --- | --- |
| `_enabled` | `True` | Whether this trigger task is enabled |
| `Prompt Text` | `["化解", "Resolve"]` | OCR texts that mark the prompt (add other languages as needed) |
| `Left` | `0.2` | Relative X (0-1) of the OCR region's top-left corner |
| `Top` | `0.25` | Relative Y (0-1) of the OCR region's top-left corner |
| `Right` | `0.8` | Relative X (0-1) of the OCR region's bottom-right corner |
| `Bottom` | `0.8` | Relative Y (0-1) of the OCR region's bottom-right corner |
| `OCR Threshold` | `0.5` | Minimum OCR confidence (0-1) to accept the prompt |
| `Click Cooldown (s)` | `0.8` | Minimum seconds between automatic right-clicks, 0-10 |

Validation matches `ScreenReadTask`: the region must be 0-1 numbers and not empty/inverted; `Prompt Text` must be a non-empty list of non-empty strings; `OCR Threshold` is 0-1; `Click Cooldown (s)` is 0-10 (booleans rejected).

### Behavior

1. The framework schedules `run()` every `trigger_interval = 0.2` seconds.
2. Returns `False` immediately if fewer than `Click Cooldown (s)` seconds have passed since the last click.
3. Runs only while the game window is in the foreground (`hwnd_window.is_foreground()`), otherwise returns `False`.
4. Calls `self.ocr(left, top, right, bottom, match=..., threshold=...)`; returns `False` when nothing matches.
5. On a hit, records `Last Prompt`, calls `self.right_click(x, y)` at the detected box centre, logs a notification (`notify=True`), and returns `True`.

Note: `Pynput`/`PyDirect` are real foreground input, so the game must be in the foreground for the click to happen; WGC can still capture while covered, but background right-clicks are not delivered.

### Tests

`TestOkSpaTasks` covers `AutoResolveTask` in the same `TaskTestCase` class (sharing one `init_ok`):

- registered as an enabled `TriggerTask` with `trigger_interval > 0` and listed in `config['trigger_tasks']`;
- default config and region/prompt/threshold/cooldown validation;
- real OCR on `tests/images/resolve_prompt.png` matches「化解」and right-clicks once inside the 1094x866 frame;
- plain `tests/images/main.png` does not click; non-foreground does not click; cooldown suppresses double clicks.

## Auto Dodge (AutoDodgeTask, trigger task)

`src/tasks/AutoDodgeTask.py` subclasses `TriggerTask` and polls the current frame continuously; when OCR detects the slow-motion "闪避" (Dodge) prompt during an enemy attack (the prompt shows a Shift key icon above the text), it presses Shift automatically while the game window is foreground.

### Settings

| Key | Default | Meaning |
| --- | --- | --- |
| `_enabled` | `True` | Whether this trigger task is enabled (the Auto Dodge switch inside the Combat Assist group) |
| `Prompt Text` | `["闪避", "Dodge"]` | OCR texts that mark the dodge prompt |
| `Dodge Key` | `"shift"` | Key to press on a hit; a single character or a framework key name such as `shift` / `space` |
| `Key Hold (s)` | `0.05` | How long the key stays down, in seconds (0-1) |
| `Left` | `0.2` | Relative X (0-1) of the OCR region's top-left corner |
| `Top` | `0.25` | Relative Y (0-1) of the OCR region's top-left corner |
| `Right` | `0.8` | Relative X (0-1) of the OCR region's bottom-right corner |
| `Bottom` | `0.8` | Relative Y (0-1) of the OCR region's bottom-right corner |
| `OCR Threshold` | `0.5` | Minimum OCR confidence (0-1) to accept the prompt |
| `Press Cooldown (s)` | `0.8` | Minimum seconds between automatic key presses, 0-10 |

Validation: the region must be 0-1 numbers with `Left < Right` and `Top < Bottom`; `Prompt Text` must be a non-empty list of non-empty strings; `OCR Threshold` is 0-1; `Press Cooldown (s)` is 0-10; `Key Hold (s)` is 0-1; `Dodge Key` is a non-empty string that is a single character or a supported ok-script named key (booleans are rejected for all numeric settings).

### Behavior

1. The framework schedules `run()` every `trigger_interval = 0.2` seconds.
2. Returns `False` while the cooldown has not elapsed or the game window is not foreground.
3. Calls `self.ocr(left, top, right, bottom, match=..., threshold=...)`; returns `False` when nothing matches.
4. On a hit it records `Last Prompt`, presses `Dodge Key` for `Key Hold (s)` via `self.send_key(key, down_time=hold, after_sleep=0.05)`, logs a notification (`notify=True`), and returns `True`.

Auto Resolve and Auto Dodge are independent trigger tasks, both enabled by default and separately switchable inside the "Combat Assist" group. `Pynput`/`PyDirect` are real foreground input, so the game must stay in the foreground and briefly uses the real keyboard/mouse.

### Tests

- Both combat tasks share the `Combat Assist` group;
- registered as an enabled `TriggerTask` with the expected defaults and full config validation;
- real OCR on `tests/images/dodge_prompt.png` matches「闪避」and calls `send_key("shift", down_time=0.05)` once;
- plain frames do not press a key; non-foreground frames do not press a key; cooldown suppresses repeat presses; `_is_foreground()` uses the framework `hwnd` object.

## Adding a Task

1. Create a module under `src/tasks/` subclassing `src.tasks.MyBaseTask.MyBaseTask`.
2. In `__init__`, set `self.name`, `self.description`, `self.default_config`, `self.config_description`; override `validate_config` / `config_type` when needed. For a resident task subclass `ok.TriggerTask.TriggerTask` (or `ok.TriggerTask`) and set `trigger_interval` plus `_enabled` in the default config. To group several tasks under one Tasks-page tab, give them the same `self.group_name` (for example `"Combat Assist"`).
3. Implement `run()` using framework APIs: `self.ocr()`, `self.find_one()`, `self.find_feature()`, `self.info_set()`, `self.log_info(..., notify=True)`, `self.sleep()`, `self.click()`.
4. Register it in `src/config.py` under `onetime_tasks` (one-time) or `trigger_tasks` (trigger).
5. Add tests under `tests/` and update translations. Keep all task tests in one `TaskTestCase` class so `init_ok` is not repeated (a second init leaves `capture_method` unset).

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

- The defaults are `capture_method=['WGC', ...]` and `interaction=['Pynput', 'PyDirect']`. WGC is verified on the real game; when WGC is unavailable the framework falls back to BitBlt, which may return stale frames while the game is covered. This game ignores `PostMessage` window-message clicks (hover only), so clicking tasks use foreground real input via `Pynput`/`PyDirect`; the game must be in the foreground and the real mouse is occupied while operating. The calling process must not run at a lower integrity level than the game (see [App configuration](configuration.md)). Do not guess process names or assets in tasks; confirmed game facts live in `src/config.py`.
