# Development and Release

This guide is for contributors who run from source, modify tasks, update templates, or publish releases. If you only want to use ok-spa, start with [Quick Start](getting-started.md).

The project uses Python 3.12, ok-script 3 (`ok-script==3.0.23`), and a PySide6 desktop UI. It is licensed under AGPL-3.0-or-later.

## Project layout

| Path | Contents |
| --- | --- |
| `src/config.py` | App defaults, task registration, and trigger branches |
| `src/tasks/` | One-time and trigger task classes |
| `src/` | Vision, input, estate, template-group, update, and diagnostic modules |
| `assets/` | Combat, coffee, card game, and shared template resources |
| `tests/` | Offline unit/task tests plus `images/` and `fixtures/` samples |
| `tools/` | Validation and MCP client scripts |
| `i18n/` | Gettext catalogs for `zh_CN` and `en_US` |
| `docs/` | Chinese and English MkDocs Material sources |
| `.github/workflows/` | Test, package, release, and optional upload workflows |

## Local setup

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt --no-deps
.\.venv\Scripts\python.exe main_debug.py
```

Do not commit `.venv/`, `logs/`, `configs/`, `screenshots/`, `cache/`, or build output.

## Tasks and settings

- One-time tasks implement `BaseTask`, live under `src/tasks/` by activity, and register in `src/config.py` under `onetime_tasks`. Periodic trigger tasks implement `TriggerTask` and register under `trigger_tasks`.
- Combat assistance triggers use their own trigger branch. Switches shown in the UI persist in task configuration; defaults belong in each task's `default_config`, with user-facing labels and help localized through gettext.
- Adding a task, changing task registration, or changing the config shape requires an app restart to appear in the UI. Python task logic alone can be reloaded while developing.
- User guides describe behavior and user-adjustable settings only. Do not put internal template names, feature-point coordinates, one-off debugging conversations, or test helper names into user documentation. If a technical detail changes usage, describe the visible behavior; otherwise keep it in source comments or development notes.

## Templates and Visual Assets

`assets/battle/` holds simplified-combat, resolve, and dodge templates. `assets/coffee/` and `assets/cardgame/` hold resources for those activities. `assets/templates/` holds shared login, story skip, and clue templates.

- Develop, calibrate, and test with real **16:9** captures. 2304×1296 is preferred for collection, with support for common 1920×1080 clients and 16:9 client areas at least 1280×720. Never stretch a 16:10 screenshot and present it as 16:9.
- 16:10 templates are legacy. Any old template not recaptured and recalibrated for 16:9 should be treated as not yet adapted.
- The Templates page group bar is for organizing multiple appearance samples or captures for different purposes, such as variants of one clue icon. Groups are stored in `ok_templates/template_groups.json`; they do not change COCO annotations or images and do not imply that any new screenshot will be recognized.
- After changing recognition rules, test positive samples, variants, occlusion, loss of focus, and non-matching screens to ensure there are no false triggers on ordinary UI.

## Checks and tests

```powershell
.\.venv\Scripts\python.exe run_tests.py
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

`tools/check.py` runs these checks together. Tests must run offline:

- Use `TaskTestCase` with real screenshots in `tests/images/`; replace input, frame sources, OCR, and waits with mocks or fakes.
- Never send real game input from a unittest or depend on a running game.
- For claim, resource-spending, and recovery logic, cover success, timeout, mismatched readings, lost foreground focus, and repeated runs.
- Prefer testing vision and input conditions, cooldowns, release, and resume rather than assuming a particular frame rate or fixed timing.

## MCP development debugging

Source runs enable the built-in MCP server by default for local debugging; release packages disable it by default. It binds only to `127.0.0.1`. The port and one-time bearer token for each launch are written to `logs/mcp/connections/<pid>-<port>.json`, and the port is configurable in the main settings. MCP can read frames, execute code, and send input; never share its token or connection files with untrusted parties.

A client wrapper is included:

```powershell
.\.venv\Scripts\python.exe tools\mcp_call.py servers
.\.venv\Scripts\python.exe tools\mcp_call.py tools
.\.venv\Scripts\python.exe tools\mcp_call.py tasks
.\.venv\Scripts\python.exe tools\mcp_call.py call screenshot
'{"source": "(self.width, self.height)"}' | .\.venv\Scripts\python.exe tools\mcp_call.py call run_code -
'{"task_ids": ["src.tasks.AutoEstateTask.AutoEstateTask"]}' | .\.venv\Scripts\python.exe tools\mcp_call.py call reload_tasks -
.\.venv\Scripts\python.exe tools\mcp_call.py wait <run_id>
```

Keep these points in mind:

- Windows PowerShell 5.1 may strip quotes from inline JSON passed to native executables. Pipe JSON through standard input or use a UTF-8 file with `@args.json`. Parameterless calls such as `screenshot` can omit arguments.
- `run_code` expects module-level `source`; do not use a top-level `return`. The last expression is the result. `self` is a fresh task instance, so changing `self.config` affects that call only. Asynchronous methods such as `ocr()` must be awaited.
- `reload_tasks` takes full task IDs returned by `tasks` (`module.Class`), not short class names. New registrations or config-shape changes still require an app restart.
- During `run_task` or `run_code`, one-time tasks stop and triggers pause, then resume afterward. Only one run can execute at a time. `stop_task` ends the run; `exit_process` exits the whole app and closes its UI, so use it sparingly.
- Use `screenshot` when you need the raw frame. For full logs, read the `run.log` at the `log_path` returned by `get_run_status`. Do not drive the same window through desktop automation while MCP calls are active.
- Real WGC capture and Pynput/PyDirect input need a normal user's interactive desktop session. Restricted sandboxes, low-integrity child processes, and headless CI cannot validate real mouse input.
- Prefer MCP for probing and verification instead of writing separate scripts that launch `init_ok` directly.

## Localization and documentation

When changing task names, config options, or user-facing messages, update both `i18n/zh_CN/LC_MESSAGES/ok.po` and `i18n/en_US/LC_MESSAGES/ok.po`, then regenerate their `ok.mo` files. Run the check to catch missing entries:

```powershell
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
```

Keep `README.md`, `README_en.md`, `docs/*.md`, and `docs/en/*.md` in sync; update `docs/mkdocs.yml` when navigation changes. Every documentation change must pass a strict build with no broken links or missing anchors and must not update only one language.

```powershell
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

## Packaging, updates, and release

- `pyappify.yml` defines the standalone Windows package, bundled Python, icons, and GitHub Releases update source. `pyappify` is a runtime component, not a local packaging CLI; do not assume `python -m pyappify` is available.
- Pushing a `v*` tag runs tests in `.github/workflows/build.yml` and packages with `ok-oldking/pyappify-action@master`. The workflow publishes the full archive, installer, and update metadata that clients use for automatic updates. Running from source never self-updates.
- Do not fabricate version numbers or create release tags casually. A real release needs an intentional version change and downloadable assets.
- Users can configure a GitHub Mirror in the About page when GitHub downloads are slow; version checks still use `api.github.com`. The environment override is `OK_SPA_UPDATE_MIRROR` and the saved setting is `configs/update_mirror.json`.
- MirrorChyan upload is optional and requires a resource ID plus `vars.MIRRORCHYAN_RID` and `secrets.MirrorChyanUploadToken`. It is not configured yet; without those values the related upload workflow skips automatically.
- When GitHub access is limited, use `gh api` or equivalent authenticated tooling. Never rewrite history or expose credentials to work around it.

## Before committing

Make sure `git status` lists only intended source, test, localization, and documentation changes, with no runtime output or private configuration. Run `tools/check.py` or the three checks above, and verify that Chinese and English user guides stay consistent. The full license is in `LICENSE`; third-party notices and sources are under `third_party/`.
