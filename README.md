<img src="icons/icon.png" width="148" alt="ok-spa 图标">

# ok-spa｜白银之城自动化助手（SilverPalace）

[English](README_en.md)

面向《白银之城》桌面的非官方自动化助手（开发中）。

**[下载 Windows 最新版](https://github.com/yiboTvT/ok-spa/releases/latest) · 交流 QQ 群：517389818**

> 🤝 **[招募共同维护者](https://github.com/yiboTvT/ok-spa/issues/1)**
>
> 想让 ok-spa 在游戏更新后也能稳定运行？欢迎一起维护 Python 自动化任务、改进图像识别，或排查 Windows 窗口问题。可以从一次小修复开始，也欢迎长期负责一个模块。点击上方链接留言，说说你想先解决的问题。

首次使用请下载发布页的 `Global` 全量 ZIP，完整解压后运行启动脚本。进入「任务 → 触发任务 → 辅助战斗」可分别开关自动化解和自动闪避。

默认按 **F9** 启动、暂停或恢复，按 **Ctrl+Alt+F8** 停止并清空一次性任务队列，保留触发任务开关。切出游戏时，辅助战斗跳过输入。
发布包默认关闭 MCP，源码开发时默认开启。

本仓库由官方 [ok-script-app](https://github.com/ok-oldking/ok-script-app) 模板初始化而来，使用 [ok-script](https://github.com/ok-oldking/ok-script) `3.0.23` 与 Qt 桌面界面运行。当前包含基础框架（分辨率约束、开发期 MCP、pyappify 打包与 GitHub Releases 自动更新）和三个业务任务，还不是可用的完整日常助手。

## 当前能做什么

- **画面文字扫描（ScreenReadTask）**：在当前帧的指定相对区域内运行 OCR（框架内置 onnxocr / PP-OCRv6），在任务信息里输出：
  - `Recognized Count`：文本框数量；
  - `Recognized Text`：文字列表；
  - `Recognized Lines`：文字、坐标、宽高与置信度；
  - 可选把带识别框的截图保存到 `screenshots/`。
- 区域参数 `Left` / `Top` / `Right` / `Bottom` 为 0–1 相对比例，带范围与 `Left < Right`、`Top < Bottom` 校验。
- **自动化解（AutoResolveTask，触发任务）**：常驻轮询画面，OCR 识别到敌人攻击的「化解」提示时，在游戏处于前台且满足冷却条件的情况下自动右键（使用 `Pynput` 前台真实输入）。提示词（默认 `化解` / `Resolve`）、识别区域、OCR 阈值与点击冷却均可在任务配置中调整。
- **自动闪避（AutoDodgeTask，触发任务）**：常驻轮询画面，OCR 识别到「闪避」提示（上方为 Shift 键图标）时，在游戏处于前台且满足冷却条件的情况下自动按下 Shift 键。提示词（默认 `闪避` / `Dodge`）、按键、按键时长、识别区域、OCR 阈值与冷却均可配置。
- 自动化解与自动闪避只列在「任务 → 触发任务 → 辅助战斗」的可折叠分支里，各有独立开关。
- Qt 界面、Debug 日志、中英文 i18n、单元测试（含 `tests/images/main.png` 的真实 OCR 测试）已可运行。

## 基础能力与限制

- 目标窗口：`src/config.py` 已填写进程名 `SilverPalaceClient-Win64-Shipping.exe`、窗口类 `UnrealWindow`，启动后自动定位游戏窗口。
- 游戏客户区：16:9 至少 1280×720，16:10 至少 1280×800。已实测 2304×1440；16:9 已通过启动尺寸测试，战斗提示位置待实测。
- 输入与抓帧：真机已验证 WGC 后台抓帧可用、`Pynput`/`PyDirect` 前台真实输入可用；`PostMessage`/`Genshin` 窗口消息点击对《白银之城》无效（仅悬停）。当前只配置前台点击：操作时游戏会切到前台并占用真实鼠标。应用需以正常完整性（中/高）启动。
- 开发期 MCP：`src/config.py` 默认开启 ok-script 内置 MCP（仅 `127.0.0.1`，token 与日志位于 `logs/mcp/`），开发代理按 [`AGENTS.md`](AGENTS.md) 约定使用 `tools/mcp_call.py` 做真机截图/OCR 探测和任务热重载；玩家运行任务不依赖 MCP。
- 打包与更新：`pyappify.yml` 配置 Windows 独立包和 GitHub Releases 更新源；`.github/workflows/build.yml` 在推送 `v*` tag 时跑测试、打包并发布 Release（`package_update: true`），客户端自动更新。源码运行不会自更新。Mirror酱尚未开通（无 RID/上传 token），上传工作流在未配置时自动跳过，接入步骤见 [`docs/development.md`](docs/development.md)。
- 品牌与图标：正式名 `ok-spa`，图标使用项目提供的成品图（见 [`icons/README.md`](icons/README.md)）。
- 尚未实现：真实游戏流程（登录、日常、战斗等）；模板自带的演示任务已删除。

## 环境与安装

要求 Windows 10/11、Python 3.12。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ --no-deps --upgrade -r requirements.txt
```

本机已创建 `.venv` 并安装好锁定依赖（ok-script 3.0.23、onnxocr-ppocrv6 等）。若 pip 收集元数据卡住，可换镜像或用 PyPI JSON API 取 wheel 直链离线安装。

下面的命令都直接调用 `.venv` 里的解释器，不需要先运行 `Activate.ps1`（可避开 Windows PowerShell 执行策略限制）。

## 运行

```powershell
.\.venv\Scripts\python.exe main_debug.py
```

- 游戏会自动按进程名定位；在界面里运行任务「画面文字扫描 / Screen Text Scan」。在任务页选择「触发任务」，展开「辅助战斗」，即可分别开关「自动化解」和「自动闪避」（两者默认启用，游戏在前台时自动生效）。需要点击/按键的任务会使用 `Pynput`/`PyDirect` 前台真实输入，操作期间游戏会位于前台。
- 截图输出目录：`screenshots/`（每次启动会清理）；日志：`logs/ok-script.log`。
- 普通模式入口：`.\.venv\Scripts\python.exe main.py`；`web_main*.py` 仅为 ok-script 3 桌面兼容别名。
- 开发期 MCP：GUI 启动后默认监听 `127.0.0.1:8765`（端口与 token 在 `logs/mcp/connections/`）。示例：`.\.venv\Scripts\python.exe tools\mcp_call.py tasks`、`… call screenshot`、`'{"source": "(self.width, self.height)"}' | … call run_code -`、`… wait <run_id>`。使用约定与安全事项见 [`AGENTS.md`](AGENTS.md) 和 [`docs/development.md`](docs/development.md)。

### 桌面快捷方式

运行一次下面的脚本，会在桌面和开始菜单创建名为「ok-spa」的快捷方式；它使用基础 Python 运行时的 `pythonw.exe` 启动 `tools\run_ok_spa.pyw`（加载 `.venv` 的依赖并运行 `main.py`），避免工作区低完整性标记导致 WGC/真实输入被系统拒绝。快捷方式不弹出控制台窗口，并带 `icons/icon.ico` 图标：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\create_shortcut.ps1
```

- 只创建桌面快捷方式：在命令末尾加 `-DesktopOnly`。
- 快捷方式记录的是仓库当前的绝对路径；移动仓库目录或重建 `.venv` 后重新运行该脚本即可刷新。
- 图标会复制到 `%LOCALAPPDATA%\ok-spa\icon.ico` 并设为中等完整性级别，快捷方式引用这份副本。这样即使 DSH 沙盒把仓库目录标成低完整性级别，桌面和开始菜单图标也能正常显示。

## 测试

```powershell
.\.venv\Scripts\python.exe run_tests.py
# 或只跑主测试文件
.\.venv\Scripts\python.exe -m unittest tests.TestMain -v
```

测试会加载 onnxocr 模型，首次需要几秒，不依赖真实游戏窗口。

一键检查（单测 + i18n + 文档严格构建）：`.\.venv\Scripts\python.exe tools\check.py`。

## 文档

- [docs/index.md](docs/index.md)：项目说明与目录结构
- [docs/getting-started.md](docs/getting-started.md)：安装、运行、测试
- [docs/configuration.md](docs/configuration.md)：`src/config.py` 配置项
- [docs/tasks.md](docs/tasks.md)：任务实现、测试与 i18n
- [docs/development.md](docs/development.md)：MCP 开发约定、打包发布与自动更新

本地预览（可选）：

```powershell
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ -r requirements-docs.txt
.\.venv\Scripts\python.exe -m mkdocs serve
```

## 目录

```text
main.py / main_debug.py      入口
src/config.py                应用与任务配置
src/tasks/MyBaseTask.py      任务基类
src/tasks/ScreenReadTask.py  首个任务：画面文字扫描
src/tasks/AutoResolveTask.py 触发任务：自动化解
src/tasks/AutoDodgeTask.py   触发任务：自动闪避
src/globals.py               应用全局对象
tests/TestMain.py            单元测试
i18n/                        中英文 .po/.mo
docs/                        中英文文档
tools/mcp_call.py            本地 MCP 客户端（开发期）
tools/check.py               一键检查脚本
AGENTS.md                    给 AI 编码代理的开发约定
pyappify.yml                 Windows 独立包与更新源配置
.github/workflows/           测试、文档、构建发布与 MirrorChyan 工作流
requirements.txt             锁定的 Qt 运行依赖
run_tests.py / run_tests.ps1 测试脚本
```

## 许可与致谢

Copyright (C) 2026 yiboTvT

本项目以 **GNU Affero General Public License v3.0 或更高版本（AGPL-3.0-or-later）** 开源，详见 [LICENSE](LICENSE)。

底层依赖涉及 ok-script（Apache-2.0 + Commons Clause 附加条款）、onnxocr-ppocrv6、ok-pyside-minimal 等，使用与再发布时请遵守各自许可。应用图标使用项目提供的成品图，游戏美术素材权利归乐元素 / Elementa Games 及原权利人所有，不适用本项目的 AGPL 许可（见 [`icons/README.md`](icons/README.md)）。

- [ok-script](https://github.com/ok-oldking/ok-script)
- [ok-script-app](https://github.com/ok-oldking/ok-script-app)
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR)
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)
