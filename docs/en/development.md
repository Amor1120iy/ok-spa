# Development and Release

## Development MCP

ok-spa uses ok-script 3's built-in MCP (Model Context Protocol) server as its development-time debugging interface. It exposes a local HTTP endpoint (default `http://127.0.0.1:8765/mcp`) bound to loopback only, generates a random bearer token per launch, and writes the connection info to `logs/mcp/connections/<pid>-<port>.json`.

- Defaults in `src/config.py`: `mcp.enabled = True`, `port = 8765`, `artifact_directory = 'logs/mcp'`, `retention_days = 7`. Set `enabled` to `False` and restart to disable it.
- MCP logs, skills, observation images and run artifacts live under `logs/mcp/` (git-ignored); `get_run_status` returns the run's log path.
- Regular players never need MCP. It lets coding agents inspect the **already running** app (screenshot, OCR/state probes, hot reload and test runs) instead of starting another window/capture context.

### Enabling in the app

Launch the GUI through the desktop shortcut `ok-spa.lnk` (normal user integrity); the app starts the server automatically from config. The GUI switch is **Settings → Basic Options → Enable MCP Server** (off by default in the framework; enabled in this project's config file).

For a console-only session:

```powershell
.\.venv\Scripts\python.exe -m ok mcp --config src.config:config
```

A project can run only one runtime at a time; close the GUI before starting the console server. Do not drive the same running window with CUA or another process while MCP is using it.

### Agent rules

The repository-root [`AGENTS.md`](https://github.com/yiboTvT/ok-spa/blob/main/AGENTS.md) requires AI coding agents to use MCP for development-time screenshots, OCR/state probes, task runs and status queries since 2026-12-15—no ad-hoc `init_ok` probe scripts and no CUA clicking in the running app. Without the game (CI), validate with `TaskTestCase` and real images in `tests/images/`, mocking input/frame sources; never put real keyboard/mouse automation tests in unittest.

### MCP client in this repo

`tools/mcp_call.py` is a small client using only the already-installed `mcp` SDK:

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py tools\mcp_call.py servers                 # current connection
& $py tools\mcp_call.py tools                   # tool names/descriptions
& $py tools\mcp_call.py skills develop          # read the ok-script develop skill
& $py tools\mcp_call.py tasks                   # registered tasks with full task_ids
& $py tools\mcp_call.py call screenshot          # save the current game frame
'{"source": "(self.width, self.height)"}' | & $py tools\mcp_call.py call run_code -
& $py tools\mcp_call.py wait <run_id>            # poll get_run_status to a terminal state
'{"task_ids": ["src.tasks.AutoEstateTask.AutoEstateTask"]}' | & $py tools\mcp_call.py call reload_tasks -
```

- Arguments: tools without arguments may omit the JSON or pass `{}`; for tools with arguments pipe the JSON to `-` (stdin) or save it as a UTF-8 file and pass `@args.json`. Windows PowerShell 5.1 strips double quotes from inline JSON passed to native executables; the client prints an explicit hint if parsing fails.
- `run_code`'s `source` runs at module level: **do not write a top-level `return`**; put the result in the final expression. `self` is a fresh `BaseTask`; `await self.ocr(...)`, `self.next_frame()`, `self.width/height` are available; changing `self.config` only affects that run.
- `task_ids` are full IDs from `tasks` (`src.tasks.XxxTask.XxxTask`), not short class names. After editing task Python code, call `reload_tasks` then verify with `run_code`/`run_task`; new task registrations or default-config shape changes need an app restart.
- `run_task` takes `file_path` (a temporary task file) for full reset→verify→run validation; `run_code` is quicker for probes. One run at a time; `stop_task(run_id)` stops a run; `exit_process(reason=...)` exits the whole app.
- While an MCP run executes, onetime tasks stop and trigger tasks pause, then resume—avoid sending real keyboard/mouse actions during an active fight; prefer read-only probes.
- Authoritative details: `.venv/Lib/site-packages/ok/agent_resources/docs/mcp.md`.

### Validation without MCP

- `tests/TestMain.py` uses `TaskTestCase` with real images (`tests/images/main.png`, `resolve_prompt.png`, `dodge_prompt.png`), runs real onnxocr/trigger logic and mocks input so unit tests never send real keys/clicks.
- In this DSH workspace `.venv` children may be Low-IL and cannot validate real WGC/foreground input; use the desktop shortcut or a normal-integrity runtime.

## One-shot checks

```powershell
.\.venv\Scripts\python.exe tools\check.py
```

Runs `run_tests.py` → `.agents/skills/ok-script-i18n/scripts/task_i18n_helper.py check --i18n i18n` → `python -m mkdocs build --strict`, returning non-zero if any step fails. `--skip-docs` / `--skip-i18n` shorten local loops.

After editing UI strings, recompile `.mo` from `.po` and run the i18n check:

```powershell
.\.venv\Scripts\python.exe -c "import polib; [polib.pofile(p).save_as_mofile(p[:-3]+'.mo') for p in ['i18n/zh_CN/LC_MESSAGES/ok.po','i18n/en_US/LC_MESSAGES/ok.po']]"
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
```

## Packaging and releases

Release artifacts are pyappify Windows standalone packages (with an embedded interpreter and dependencies); running from source never self-updates.

- `pyappify.yml`: `uac: true`, icon `icons/icon.png`, `main.py`, `requirements.txt` installed with `--no-deps`, `use_pythonw: true`, `show_add_defender: true`; one Global profile whose only update source is GitHub Releases `yiboTvT/ok-spa`. `git_url` is omitted so pyappify-action packages the local checkout instead of cloning an update repository.
- `.github/workflows/build.yml`: triggered only by `v*` tags: checkout → Python 3.12 → install pinned `--no-deps` requirements → run `run_tests.py` → set `APP_VERSION` (tag without leading `v`) → `ok-oldking/pyappify-action@master` (`add_version_name: true`, `package_update: true`) → `softprops/action-gh-release@v2` uploading `pyappify_dist/*`.
- To release: commit all changes, ensure tests pass, then `git tag v0.2.0` and push the tag. The version comes from the tag; `src/config.py` stays `dev`.
- There is no local build CLI: the `pyappify` package is the runtime component (`pyappify.exe` is only a placeholder entry point; `python -m pyappify` does not exist), and real builds are produced by `ok-oldking/pyappify-action@master` in CI. Locally you can only validate the YAML (`python -c "import yaml; yaml.safe_load(open('pyappify.yml', encoding='utf-8'))"`); artifacts and update indexes are authoritative from a tag-triggered workflow run.

## GitHub mirror for app updates

`src/update_mirror.py` rewrites pyappify 1.0.28's download entry points at startup (`main.py` calls `install_update_mirror()` and `install_update_mirror_ui()`): `package_update._open` handles the version index JSON and delta/full package downloads, and `package_range.RemoteFile._open` handles ranged reads of the full package. Both rewrite HTTPS URLs on `github.com` / `raw.githubusercontent.com` / `gist.githubusercontent.com` to the mirror. The mirror input is inserted into the App update card (between the version controls and the changelog) by `install_update_mirror_ui()` wrapping `ok.ui.qt.about.UpdateCard.UpdateCard.__init__`; it is not a Settings entry. Its value is stored separately in `configs/update_mirror.json` (`Config('update_mirror', {'mirror': ''})`), default empty = direct, and is saved 400 ms after typing stops or on focus loss/Enter. The `OK_SPA_UPDATE_MIRROR` environment variable takes precedence (`direct`/`off` disables the mirror). `api.github.com` and MirrorChyan links are not rewritten. If a `pyappify` upgrade renames or changes the signature of these internals, update the wrapper and re-run `tests/TestUpdateMirror.py`.

## MirrorChyan (optional, not enabled yet)

MirrorChyan requires registering a project to obtain a resource ID (RID) and upload token. This project has neither yet, so:

1. `pyappify.yml` has no mirrorchyan source (adding one without a RID would break update checks).
2. The upload job in `.github/workflows/mirrorchyan.yml` carries `if: ${{ vars.MIRRORCHYAN_RID != '' }}` (GitHub does not allow referencing secrets directly in a job `if`), so it is skipped until an RID is configured. Once configured it uploads on `v*` tag pushes or manual `workflow_dispatch`, using `vars.MIRRORCHYAN_RID` as rid and `secrets.MirrorChyanUploadToken` as token (if the RID is set but the token is missing, the upload step fails with a clear error); optional `vars.MIRRORCHYAN_OS` / `vars.MIRRORCHYAN_ARCH` default to `win` / `x64`, set them to what MirrorChyan requires. `.github/workflows/mirrorchyan_release_note.yml` syncs release notes on release edit/publish or manual dispatch and is also gated on the RID.
3. To enable: register the project → set `vars.MIRRORCHYAN_RID` and `secrets.MirrorChyanUploadToken` under repository Settings → Secrets and variables → Actions → add `- type: mirrorchyan` / `rid: <RID>` at the top of `pyappify.yml`'s `update.sources` → uncomment the matching `mirrorchyan_rid` in `src/config.py` → the next tag release uploads automatically.

## Change checklist

- `tools/check.py` is fully green (tests, docs, i18n).
- Task/trigger changes: verify in the live app with MCP `reload_tasks` + `run_code` (or `run_task`) using read-only probes where possible, then confirm manually in-game.
- Never commit `.venv/`, `cache/`, `logs/`, `screenshots/`, `site/`, `configs/`, `pyappify_dist/`.
- Before release confirm `AGENTS.md`, both READMEs and docs match the configuration.
