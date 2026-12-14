# App Configuration

Application configuration lives in `src/config.py`.

## UI and Basics

- `gui_title`: window title, now fixed as `ok-spa`.
- `gui_icon`: window icon, using `icons/icon.png` / `icons/icon.ico` (derived from the official *Silver Palace* app artwork; see `icons/README.md`).
- `config_folder`: user config directory, default `configs/`.
- `screenshots_folder`: task screenshots directory, default `screenshots/`, cleared at launch.
- `version`: `dev`; packaging and version injection are not configured.
- `my_app`: global singleton `src.globals.Globals`.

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
    # 'exe': ['SilverPalace.exe'],
    # 'hwnd_class': '...',
    'interaction': ['Pynput', 'PostMessage', 'Genshin', 'PyDirect', 'ForegroundPostMessage'],
    'capture_method': ['WGC', 'BitBlt_RenderFull', 'BitBlt'],
    'check_hdr': False,
    'force_no_hdr': False,
    'require_bg': True,
}
```

- `exe` and `hwnd_class` are intentionally unset because they are unconfirmed. Without them, ok-script lists all visible windows and lets you choose one in the GUI.
- Once the real process name and window class are known, uncomment and fill them to narrow window matching.
- `interaction` and `capture_method` are priority lists; background capture/input is preferred by default and still needs verification on the real game.
- HDR is neither warned nor forced off by default.

## Other Targets and Resolution

- Only the Windows desktop target is configured; no `adb` or `browser`.
- `supported_resolution` is omitted: the first feature only scans a text region, so no aspect ratio or minimum resolution is enforced yet.
- `global_configs` keeps a sample hotkey option (`key_config_option`) unused by the current task; reuse or remove it when real input actions are added.

## Task Registration

```python
'onetime_tasks': [
    ['src.tasks.ScreenReadTask', 'ScreenReadTask'],
    ['ok', 'DiagnosisTask'],
],
'trigger_tasks': [],
```

`DiagnosisTask` is the built-in diagnostic task from ok-script.

## Not Configured Yet

- Community links.
- Game executable name, window class, window resolution.
- Update repository (pyappify), MirrorChyan, EXE packaging, and release workflows.
