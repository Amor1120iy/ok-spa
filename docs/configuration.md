# 应用配置

应用配置位于 `src/config.py`，主要字段如下。

## 界面与基础信息

- `gui_title`：窗口标题，已确定为 `ok-spa`。
- `gui_icon`：窗口图标，使用 `icons/icon.png` / `icons/icon.ico`（使用项目提供的成品图，见 `icons/README.md`）。
- 源码版换图后运行 `tools/create_shortcut.ps1`，窗口和快捷方式共享任务栏标识。若固定项仍是旧图，请取消固定后从开始菜单重新固定。
- `config_folder`：用户配置保存目录，默认 `configs/`。
- `screenshots_folder`：任务截图目录，默认 `screenshots/`，程序启动时会清理。
- `version`：源码中为 `dev`；打 tag 发布时由 `build.yml` 从 tag 注入版本号并交给 pyappify 打包。
- `my_app`：全局单例对象 `src.globals.Globals`。
- `links.default`：关于页链接（GitHub 仓库、分享页、FAQ）。
- `global_configs`：空列表。模板遗留的鸣潮热键示例已移除；以后加全局快捷键再用 `ConfigOption` 注册。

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
    'exe': ['SilverPalaceClient-Win64-Shipping.exe'],
    'hwnd_class': 'UnrealWindow',
    'interaction': ['Pynput', 'PyDirect'],
    'capture_method': ['WGC', 'BitBlt_RenderFull', 'BitBlt'],
}
```

- `exe` 已填写实测的《白银之城》PC 客户端进程名 `SilverPalaceClient-Win64-Shipping.exe`（启动器拉起后的游戏进程）。填写后框架会自动定位该进程的可见窗口，无需在界面里手动选择；若想手动选窗口，可在设置中清空该列表。
- 窗口类名实测为 `UnrealWindow`，窗口标题为 `'SilverPalace  '`（末尾带两个空格），客户区 `2304x1440`、无边框全屏。已填写 `hwnd_class: 'UnrealWindow'` 与 `exe` 共同定位；不填写 `title`，避免标题空格或版本变化导致匹配失败。另：不限制 `hwnd_class` 时，ok-script 3.0.23 会对所有可见顶层窗口调用 psutil 读取进程信息，若存在属于已退出进程的残留窗口，会每 0.2 秒刷出大量 `get_exe_by_hwnd ... NoSuchProcess` 日志；填写 `hwnd_class` 可避免这种刷屏。
- `interaction` 为输入方式优先级，只保留 `Pynput`、`PyDirect` 两种前台真实输入，列表第一项 `Pynput` 是默认输入方式。实机测试结论：此游戏不接受窗口消息点击——`PostMessage`/`Genshin` 这类 `WM_LBUTTONDOWN/UP` 消息只能让鼠标悬停的条目变暗，不能改变选中项与右侧详情；即使游戏在前台，投递消息也无效，因此不再放入列表。`Pynput`、`PyDirect` 在游戏位于前台时使用真实鼠标输入，均已实测可切换左侧列表条目。默认用 `Pynput` 时会把游戏窗口带到前台并移动/使用真实鼠标，点击期间会占用前台与鼠标。
- `capture_method` 为截图方式优先级，默认 `WGC` 按窗口句柄抓取画面，失败时依次回退到 `BitBlt_RenderFull`、`BitBlt`。真实《白银之城》窗口上已实测 `WGC` 可用（2304x1440，连续抓帧内容会变化）；若 WGC 不可用而回退 BitBlt，游戏被其他窗口遮挡时可能拿到旧帧，不能直接当成实时画面。注意：调用 WGC 的进程完整性级别不能低于目标游戏：低完整性进程会被系统拒绝（WGC 返回 `E_ACCESSDENIED (0x80070005)`），请以正常完整性（中/高）启动应用。
- `require_bg`、`check_hdr`、`force_no_hdr` 等键不会被 ok-script 3.0.23 读取，已从配置中移除。

- 项目当前不启用后台点击，也不配置 `child_session`；点击一律使用前台真实输入。

## 其他目标与分辨率

- 当前只配置 Windows 桌面，不配置 `adb`、`browser`。
- `resolution_modes` 按启动时的游戏画面检查尺寸：16:9 至少 1280×720，16:10 至少 1280×800，比例容差 1%。实测客户区为 2304×1440，16:9 的提示位置待实测。
- **F9** 默认启动、暂停或恢复，可在设置中修改。**Ctrl+Alt+F8** 取消启动或暂停调度，并清空一次性任务，保留触发任务开关。MCP 独占执行时请用 `stop_task`。
- 自动化解与自动闪避在 OCR 前和输入前均检查游戏焦点。失焦、窗口状态未知或执行器暂停时跳过操作，回到游戏后重新识别。
- 窗口断开时由后台监视器指数退避刷新连接，最多每 30 秒重试一次；不会拉起游戏、覆盖用户暂停，也不会干扰 MCP 独占执行。重新绑定后写入连接事件日志。

## 任务注册

```python
'onetime_tasks': [
    ['src.tasks.ScreenReadTask', 'ScreenReadTask'],
    ['ok', 'DiagnosisTask'],
],
'trigger_tasks': [
    ['src.tasks.AutoResolveTask', 'AutoResolveTask'],  # 常驻触发任务：出现「化解」提示时自动右键
    ['src.tasks.AutoDodgeTask', 'AutoDodgeTask'],      # 常驻触发任务：出现「闪避」提示时自动按 Shift
],
```

`DiagnosisTask` 是 ok-script 自带的诊断任务。`trigger_tasks` 中的任务以 `TriggerTask` 形式常驻轮询，可在任务界面开启、关闭或调整参数（见[任务开发](tasks.md)）。`AutoResolveTask` 与 `AutoDodgeTask` 默认启用，均设置 `trigger_branch = "Combat Assist"`，因此在「触发任务」列表的「辅助战斗」分支里各显示一行及独立开关。展开或折叠分支不会改变开关状态。

## 开发期 MCP

```python
'mcp': {
    'enabled': True,
    'port': 8765,
    'artifact_directory': 'logs/mcp',
    'retention_days': 7,
}
```

- 这是 ok-script 内置的本地开发调试接口，只监听 `127.0.0.1`，连接信息（url、pid、token）写在 `logs/mcp/connections/<pid>-<port>.json`，`logs/` 不会提交；普通用户玩游戏不需要它。
- 开发代理按仓库根目录 [`AGENTS.md`](https://github.com/yiboTvT/ok-spa/blob/main/AGENTS.md) 的约定，用 `tools/mcp_call.py` 通过 MCP 做截图、OCR/状态探测、热重载任务和试跑；细节与安全注意事项见[开发与发布](development.md)。
- 开启后 GUI 运行期间本地会多一个 MCP 端口；不想开时把 `enabled` 改为 `False` 后重启即可。测试/CI 使用 `TaskTestCase`，不会自动启动 MCP。

## 打包、发布与自动更新

- `pyappify.yml`：Windows 独立安装包配置（`uac: true`、`main.py`、`--no-deps`、`use_pythonw`、`show_add_defender`），当前只启用 **GitHub Releases** 更新源。
- `.github/workflows/build.yml`：推送 `v*` tag 时在 `windows-latest` 上安装锁定依赖、运行测试、用 `pyappify-action` 打包（`package_update: true`）并把产物发布到 GitHub Releases；`APP_VERSION` 由 tag 去掉前缀 `v` 得到。
- 自动更新使用打包产物里的 `pyappify-package.json` / `app.json` 与 Release 中的 update 索引/全量增量包；**源码运行或 `main_debug.py` 不会自更新**。
- Mirror酱尚未开通：没有资源 ID 与上传凭据，`pyappify.yml` 里没有加 mirrorchyan 源，相关上传工作流在未配置 `vars.MIRRORCHYAN_RID` 时自动跳过；以后开通再按 `docs/development.md` 接入。

## 尚未配置的内容

- 社区链接。
- Mirror酱资源 ID 与上传 token（`vars.MIRRORCHYAN_RID` / `secrets.MirrorChyanUploadToken`）。
