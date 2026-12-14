# 应用配置

应用配置位于 `src/config.py`，主要字段如下。

## 界面与基础信息

- `gui_title`：窗口标题，已确定为 `ok-spa`。
- `gui_icon`：窗口图标，使用 `icons/icon.png` / `icons/icon.ico`（基于《白银之城》官方 App 图标加工，见 `icons/README.md`）。
- `config_folder`：用户配置保存目录，默认 `configs/`。
- `screenshots_folder`：任务截图目录，默认 `screenshots/`，程序启动时会清理。
- `version`：`dev`；当前未接入自动打包与版本注入。
- `my_app`：全局单例对象 `src.globals.Globals`。

## OCR

```python
'ocr': {
    'lib': 'onnxocr',
    'auto_simplify': True,
    'params': {'use_openvino': True},
}
```

- 使用 ok-script 内置的 onnxocr（PP-OCRv6 小型中英模型），模型随 `onnxocr-ppocrv6` 包提供，不需要另外下载。
- `use_openvino=True` 时在 CPU 上使用 OpenVINO 推理，缓存位于 `cache/openvino`；不可用时会自动回退。

## Windows 运行目标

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

- `exe`、`hwnd_class` 尚未确认，故意保持未填写；此时框架会列出所有可见窗口供你在界面中选择。
- 确认游戏进程名与窗口类名后，取消注释并填写实际值即可缩小窗口匹配范围，避免每个游戏窗口都出现在选择列表中。
- `interaction` 为输入方式优先级，`capture_method` 为截图方式优先级；默认优先后台截图与后台输入，具体是否对《白银之城》生效需要真机验证。
- HDR 默认不强制关闭也不提示。

## 其他目标与分辨率

- 当前只配置 Windows 桌面，不配置 `adb`、`browser`。
- 未设置 `supported_resolution`：首期只做区域文字扫描，不额外限制宽高比和最小分辨率；等真机确认游戏窗口尺寸后再补充。
- `global_configs` 中保留了一个快捷键配置示例（`key_config_option`），当前任务尚未使用，后续做真实操作时可直接沿用或删改。

## 任务注册

```python
'onetime_tasks': [
    ['src.tasks.ScreenReadTask', 'ScreenReadTask'],
    ['ok', 'DiagnosisTask'],
],
'trigger_tasks': [],
```

`DiagnosisTask` 是 ok-script 自带的诊断任务。后续任务按同样格式注册。

## 尚未配置的内容

- 社区链接。
- 游戏进程名、窗口类名、窗口分辨率。
- 更新仓库（pyappify）、Mirror酱、EXE 打包与发布工作流。
