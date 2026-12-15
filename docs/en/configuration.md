# App Configuration

Application configuration lives in `src/config.py`.

## UI and Basics

- `gui_title`: window title, now fixed as `ok-spa`.
- `gui_icon`: window icon, using `icons/icon.png` / `icons/icon.ico` (based on the supplied project artwork; see `icons/README.md`).
- Source builds: run `tools/create_shortcut.ps1` after changing icons. The shortcut and window share a taskbar ID; re-pin stale shortcuts.
- `config_folder`: user config directory, default `configs/`.
- `screenshots_folder`: task screenshots directory, default `screenshots/`, cleared at launch.
- `version`: `dev` in source; on a release tag `build.yml` injects the version derived from the tag and passes it to pyappify.
- `my_app`: global singleton `src.globals.Globals`.
- `links.default`: About-page links (GitHub repository, share page, FAQ).
- `global_configs`: empty list. The template's Wuthering Waves hotkey sample was removed; register future global hotkeys with `ConfigOption`.

## OCR

```python
'ocr': {
    'lib': 'onnxocr',
    'auto_simplify': True,
    'params': {'use_openvino': True},
}
```

- Uses ok-script's bundled onnxocr (PP-OCRv6 small Chinese/English models) shipped with the `onnxocr-ppocrv6` package; no extra model download.
- `use_openvino=True` runs on CPU via OpenVINO with cache in `cache/openvino`; the framework falls back if unavailable.

## Windows Target

```python
'windows': {
    'exe': ['SilverPalaceClient-Win64-Shipping.exe'],
    'hwnd_class': 'UnrealWindow',
    'interaction': ['Pynput', 'PyDirect'],
    'capture_method': ['WGC', 'BitBlt_RenderFull', 'BitBlt'],
}
```

- `exe` now contains the confirmed PC client process name `SilverPalaceClient-Win64-Shipping.exe` (the game process started by the launcher). ok-script locates its visible window automatically, so manual window selection is unnecessary; clear the list in settings to pick a window manually again.
- The measured window class is `UnrealWindow`, the title is `'SilverPalace  '` (two trailing spaces), and the client area is `2304x1440` borderless fullscreen. `hwnd_class: 'UnrealWindow'` together with `exe` identifies the window; `title` is left out to avoid breaking on title whitespace or version changes. Note: without `hwnd_class`, ok-script 3.0.23 calls psutil for every visible top-level window; a leftover window owned by an exited process then floods the log every 0.2 s with `get_exe_by_hwnd ... NoSuchProcess` errors. Setting `hwnd_class` avoids that flood.
- `interaction` is the input priority list and keeps only the two foreground real-input methods, `Pynput` and `PyDirect`; its first entry, `Pynput`, is the default. Real-game testing shows that this game does not accept window-message clicks: `PostMessage` / `Genshin` style `WM_LBUTTONDOWN/UP` messages only darken a hovered list row and never change the selected item or the right-hand details; they also have no effect while the game is already foreground, so they are no longer listed. `Pynput` and `PyDirect` use real mouse input when the game is foreground, and both selected list rows successfully in testing. With the `Pynput` default, the game window is brought to the foreground and the real mouse is moved/used, so it occupies the foreground and mouse while clicking.
- `capture_method` is the capture priority list; `WGC` is tried first to capture the target window, falling back to `BitBlt_RenderFull` and then `BitBlt`. `WGC` has been verified on the real *Silver Palace* window (2304x1440, consecutive frames change). If WGC is unavailable and the fallback BitBlt path is used, it may return stale frames while the game is covered by other windows, so it must not be treated as a live frame. Note: the calling process must not run at a lower integrity level than the game: Low-IL processes are refused by Windows (WGC returns `E_ACCESSDENIED (0x80070005)`). Start the app at normal (Medium/High) integrity.
- Keys such as `require_bg`, `check_hdr`, and `force_no_hdr` are not read by ok-script 3.0.23 and have been removed from the configuration.

- Background clicking is not enabled and `child_session` is not configured; clicking always uses foreground real input.

## Other Targets and Resolution

- Only the Windows desktop target is configured; no `adb` or `browser`.
- `resolution_modes` checks the startup frame with a 1% ratio tolerance: at least 1280×720 for 16:9 or 1280×800 for 16:10. The measured client area is 2304×1440. Prompt locations on 16:9 still need in-game verification.
- **F9** starts, pauses or resumes by default and can be changed in Settings. **Ctrl+Alt+F8** cancels startup or pauses scheduling and clears one-time tasks, preserving trigger switches. Use `stop_task` during exclusive MCP runs.
- Auto Resolve and Auto Dodge check focus before OCR and again before input. They skip actions when paused or when focus is lost or unknown, then scan again when the game regains focus.
- When the game window disappears, a background monitor refreshes the binding with exponential backoff, up to one retry every 30 seconds. It never launches the game, overrides a user pause, or interferes with an exclusive MCP run.

## Task Registration

```python
'onetime_tasks': [
    ['src.tasks.ScreenReadTask', 'ScreenReadTask'],
    ['ok', 'DiagnosisTask'],
],
'trigger_tasks': [
    ['src.tasks.AutoResolveTask', 'AutoResolveTask'],  # resident trigger: right-click on the resolve prompt
    ['src.tasks.AutoDodgeTask', 'AutoDodgeTask'],      # resident trigger: press Shift on the dodge prompt
],
```

`DiagnosisTask` is the built-in diagnostic task from ok-script. Tasks under `trigger_tasks` are resident `TriggerTask`s that poll when enabled (see [Task development](tasks.md)). `AutoResolveTask` and `AutoDodgeTask` are enabled by default and both set `trigger_branch = "Combat Assist"`, placing each row and its own switch in that branch of the Triggers list. Expanding or collapsing the branch does not change the switches.

## Development MCP

```python
'mcp': {
    'enabled': True,
    'port': 8765,
    'artifact_directory': 'logs/mcp',
    'retention_days': 7,
}
```

- This is ok-script's built-in local development/debug interface. It listens on `127.0.0.1` only, and the connection info (url, pid, token) is written to `logs/mcp/connections/<pid>-<port>.json`; `logs/` is never committed. Regular players do not need it.
- Following the repository-root [`AGENTS.md`](https://github.com/yiboTvT/ok-spa/blob/main/AGENTS.md), coding agents use `tools/mcp_call.py` over MCP for screenshots, OCR/state probes, hot reloading tasks and test runs; details and safety notes are in [Development and Release](development.md).
- While enabled, the running GUI exposes one local MCP port; set `enabled` to `False` and restart to turn it off. Tests/CI use `TaskTestCase` and never start MCP automatically.

## Packaging, Releases and Auto-Update

- `pyappify.yml`: Windows standalone installer config (`uac: true`, `main.py`, `--no-deps`, `use_pythonw`, `show_add_defender`); currently only the **GitHub Releases** update source is enabled.
- `.github/workflows/build.yml`: pushing a `v*` tag installs the pinned dependencies on `windows-latest`, runs tests, builds with `pyappify-action` (`package_update: true`) and publishes the assets to GitHub Releases; `APP_VERSION` is the tag without the leading `v`.
- Auto-update reads `pyappify-package.json` / `app.json` inside the packaged app plus the update index/full and delta packages in the Release; **running from source or `main_debug.py` never self-updates**.
- MirrorChyan is not enabled yet: there is no resource ID or upload credential, so `pyappify.yml` has no mirrorchyan source and the related upload workflow is skipped unless `vars.MIRRORCHYAN_RID` is configured. See `docs/development.md` for enabling it later.

## Not Configured Yet

- Community links.
- MirrorChyan resource ID and upload token (`vars.MIRRORCHYAN_RID` / `secrets.MirrorChyanUploadToken`).
