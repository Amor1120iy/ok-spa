# Development and Release

This guide is for contributors who want to run from source, modify tasks, adjust templates, or publish releases. If you only want to use ok-spa, start with [Quick Start](getting-started.md).

The project uses Python 3.12, ok-script 3 (`ok-script==3.0.23`), and a PySide6 desktop UI. It is licensed under AGPL-3.0-or-later.

## Project layout

| Path | Contents |
| --- | --- |
| `src/config.py` | App defaults, task registration, and trigger branches |
| `src/tasks/` | One-time tasks and background trigger tasks |
| `src/` | Vision, input, estate flow, template groups, updates, diagnostics, and related modules |
| `assets/` | Combat, Coffee Workshop, Redvine Card Game, and shared template assets |
| `tests/` | Offline unit and task tests, plus samples under `images/` and `fixtures/` |
| `tools/` | Check scripts and the MCP debugging client |
| `i18n/` | Gettext catalogs for `zh_CN` and `en_US` |
| `docs/` | Chinese and English documentation sources built with MkDocs |
| `.github/workflows/` | Test, packaging, release, and optional upload workflows |

## Running locally

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt --no-deps
.\.venv\Scripts\python.exe main_debug.py
```

`.venv/`, `logs/`, `configs/`, `screenshots/`, `cache/`, `site/`, and build output are local runtime artifacts and should not be committed.

## Tasks and settings

- One-time tasks run manually and subclass `BaseTask`. Place them under `src/tasks/` by activity and register them in `onetime_tasks` in `src/config.py`. Periodic background tasks subclass `TriggerTask` and register in `trigger_tasks`; combat assistance uses its own `trigger_branch`.
- Store task setting defaults in the task class's `default_config` and help text in `config_description`. Task names, prompts, and option labels are provided through gettext.
- Adding a task or changing task registration or configuration structure requires an app restart to appear in the UI. When only changing task Python logic, the module can be reloaded during development.
- User documentation describes observable behavior and settings users can change. Template names, feature-point coordinates, test helper names, and details from a particular debugging session belong in source comments or development notes. If a technical detail affects usage, express it in terms of what users can see and do.

## Templates and visual assets {#templates-and-visual-assets}

`assets/battle/` holds templates for Simplified Combat, resolve, and dodge. `assets/coffee/` and `assets/cardgame/` hold assets for those activities, and `assets/templates/` holds shared templates for login, story skip, clues, and similar UI.

- Develop, capture, calibrate, and test with real **16:9** screens. Prefer collecting at 2304×1296, while supporting common resolutions such as 1920×1080 and client areas down to 1280×720. Never stretch a 16:10 screenshot and treat it as a 16:9 sample.
- 16:10 templates are kept only for legacy compatibility. Treat old 16:10 templates as not yet adapted to 16:9 until they are recaptured and recalibrated.
- Groups on the Templates page organize multiple appearance samples or captures for different purposes, such as variants of one clue icon. Groups are stored in `ok_templates/template_groups.json`; they do not change source template images or COCO annotations, and do not mean that any new screenshot will be recognized.
- After changing recognition rules, test positive samples, appearance variants, occlusion, loss of focus, and non-matching screens to confirm there are no false triggers on ordinary UI.

## Checks and tests

```powershell
.\.venv\Scripts\python.exe run_tests.py
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

`tools/check.py` runs these checks together. Tests must run offline:

- Use `TaskTestCase` with real screenshots from `tests/images/`; replace input, frame sources, OCR, and waits with mocks or fakes.
- Never send real game keyboard or mouse input from a unit test, and do not depend on a running game.
- For claim, resource-spending, and recovery logic, cover at least success, timeout, mismatched readings, lost foreground focus, and repeated runs.
- Vision and input checks should verify screen conditions, cooldowns, key release, and resuming execution rather than assuming a frame rate or fixed timing.

## Debugging with MCP

Source runs enable the built-in MCP server by default; release packages disable it by default. It listens only on `127.0.0.1`. For each launch, the port and a one-time bearer token are written to `logs/mcp/connections/<pid>-<port>.json`; the port can be changed in the main configuration. MCP can read frames, execute code, and send input, so never share its token or connection file with anyone you do not trust.

A wrapper client is included:

```powershell
.\.venv\Scripts\python.exe tools\mcp_call.py servers
.\.venv\Scripts\python.exe tools\mcp_call.py tools
.\.venv\Scripts\python.exe tools\mcp_call.py tasks
.\.venv\Scripts\python.exe tools\mcp_call.py call screenshot
'{"source": "(self.width, self.height)"}' | .\.venv\Scripts\python.exe tools\mcp_call.py call run_code -
'{"task_ids": ["src.tasks.AutoEstateTask.AutoEstateTask"]}' | .\.venv\Scripts\python.exe tools\mcp_call.py call reload_tasks -
.\.venv\Scripts\python.exe tools\mcp_call.py wait <run_id>
```

Key points:

- Windows PowerShell 5.1 may strip quotes from inline JSON passed to native executables. Pass JSON for tool calls on standard input, or write it to a UTF-8 file and use `@args.json`. Calls without arguments, such as `screenshot`, can omit it.
- `run_code` takes module-level `source`; do not write a top-level `return`. The final expression is the result. `self` is a fresh task instance, so changing `self.config` affects only that call. Asynchronous methods such as `ocr()` must be awaited.
- `reload_tasks` takes the full task IDs printed by `tasks` (`module.Class`), not short class names. New task registrations or configuration-shape changes still require an app restart.
- During `run_task` or `run_code`, one-time tasks stop and trigger tasks pause, then resume afterward. Only one run can execute at a time. `stop_task` ends the current run; `exit_process` exits the whole app and closes its window, so use it with care.
- Use `screenshot` for a raw frame. For full logs, read the `run.log` at the `log_path` returned by `get_run_status`. Do not operate the same window through desktop automation while MCP calls are running.
- Real WGC screen capture and Pynput/PyDirect input need a normal user's interactive desktop session. Restricted sandboxes, low-privilege child processes, and headless CI cannot validate real mouse and keyboard input.
- Prefer the built-in MCP for debugging and verification instead of creating separate scripts that launch `init_ok` directly.

## Localization and documentation

When changing task names, setting descriptions, or user-facing text, update both `i18n/zh_CN/LC_MESSAGES/ok.po` and `i18n/en_US/LC_MESSAGES/ok.po`, then regenerate the corresponding `ok.mo` files. Check for missing entries with:

```powershell
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
```

Documentation changes must update `README.md`, `README_en.md`, `docs/*.md`, and `docs/en/*.md` together. Check `docs/mkdocs.yml` when navigation changes. Finish with a strict build to catch broken links, missing anchors, or pages updated in only one language:

```powershell
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

## Packaging, updates, and release

- `pyappify.yml` defines the standalone Windows package, bundled Python, icons, and GitHub Releases update source. `pyappify` is a runtime component, not a local packaging CLI; `python -m pyappify` is not supported.
- Pushing a `v*` tag starts `.github/workflows/build.yml`, which runs tests and packages with `ok-oldking/pyappify-action@master`. The workflow publishes the full archive, installer, update metadata, and other assets that clients use for automatic updates. Source runs never self-update.
- Before a release, confirm there is a real version change and downloadable Release assets. Do not fabricate version numbers or create tags casually.
- If GitHub downloads are slow, users can configure GitHub Mirror on the About page; checking the version list still contacts `api.github.com`. The setting is stored in `configs/update_mirror.json` and can also be set with the `OK_SPA_UPDATE_MIRROR` environment variable.
- MirrorChyan is an optional upload destination. It requires a resource ID and `vars.MIRRORCHYAN_RID` plus `secrets.MirrorChyanUploadToken`. It is not enabled yet; without those values the upload workflow skips automatically.
- When GitHub pushes are restricted, use `gh api` or equivalent authenticated methods. Never rewrite commit history or expose credentials to work around it.

## Before committing

Make sure `git status` contains only the intended source, test, localization, and documentation changes, with no runtime artifacts or private configuration. Run `tools/check.py` or the three checks above, and verify that the Chinese and English user guides say the same thing. The full license is in [`LICENSE`](https://github.com/yiboTvT/ok-spa/blob/main/LICENSE); third-party sources and original licenses are under [`third_party/`](https://github.com/yiboTvT/ok-spa/tree/main/third_party).
