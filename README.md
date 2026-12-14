<img src="icons/icon.png" width="148" alt="ok-spa 图标">

# ok-spa

[English](README_en.md)

面向《白银之城》桌面的非官方自动化助手（开发中）。

本仓库由官方 [ok-script-app](https://github.com/ok-oldking/ok-script-app) 模板初始化而来，使用 [ok-script](https://github.com/ok-oldking/ok-script) `3.0.23` 与 Qt 桌面界面运行。当前只是骨架加第一个验证任务，不是可用的完整日常助手。

## 当前能做什么

- **画面文字扫描（ScreenReadTask）**：在当前帧的指定相对区域内运行 OCR（框架内置 onnxocr / PP-OCRv6），在任务信息里输出：
  - `Recognized Count`：文本框数量；
  - `Recognized Text`：文字列表；
  - `Recognized Lines`：文字、坐标、宽高与置信度；
  - 可选把带识别框的截图保存到 `screenshots/`。
- 区域参数 `Left` / `Top` / `Right` / `Bottom` 为 0–1 相对比例，带范围与 `Left < Right`、`Top < Bottom` 校验。
- Qt 界面、Debug 日志、中英文 i18n、单元测试（含 `tests/images/main.png` 的真实 OCR 测试）已可运行。

## 尚未完成

- 真实游戏流程（登录、日常、战斗等）均未实现；模板自带的演示任务已删除。
- `src/config.py` 未填写游戏进程名与窗口类名，启动后需要从可见窗口列表选择游戏窗口。
- 未验证《白银之城》上的 WGC/BitBlt 截图与后台输入兼容性。
- 正式品牌名已确定为 `ok-spa`，应用图标已基于《白银之城》官方 App 图标加工（见 [`icons/README.md`](icons/README.md)）；分辨率约束、打包发布、Mirror酱、自动更新尚未接入（仓库位于 <https://github.com/yiboTvT/ok-spa>，模板的 `pyappify.yml`、`build.yml`、Mirror酱工作流已移除，等发布渠道确定后再接回）。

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

- 在界面里选择游戏窗口，运行任务「画面文字扫描 / Screen Text Scan」。
- 截图输出目录：`screenshots/`（每次启动会清理）；日志：`logs/ok-script.log`。
- 普通模式入口：`.\.venv\Scripts\python.exe main.py`；`web_main*.py` 仅为 ok-script 3 桌面兼容别名。

## 测试

```powershell
.\.venv\Scripts\python.exe run_tests.py
# 或只跑主测试文件
.\.venv\Scripts\python.exe -m unittest tests.TestMain -v
```

测试会加载 onnxocr 模型，首次需要几秒，不依赖真实游戏窗口。

## 文档

- [docs/index.md](docs/index.md)：项目说明与目录结构
- [docs/getting-started.md](docs/getting-started.md)：安装、运行、测试
- [docs/configuration.md](docs/configuration.md)：`src/config.py` 配置项
- [docs/tasks.md](docs/tasks.md)：任务实现、测试与 i18n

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
tests/TestMain.py            单元测试
i18n/                        中英文 .po/.mo
docs/                        中英文文档
requirements.txt             锁定的 Qt 运行依赖
run_tests.py / run_tests.ps1 测试脚本
```

## 许可与致谢

Copyright (C) 2026 yiboTvT

本项目以 **GNU Affero General Public License v3.0 或更高版本（AGPL-3.0-or-later）** 开源，详见 [LICENSE](LICENSE)。

底层依赖涉及 ok-script（Apache-2.0 + Commons Clause 附加条款）、onnxocr-ppocrv6、ok-pyside-minimal 等，使用与再发布时请遵守各自许可。应用图标基于《白银之城》官方 App 图标加工，游戏美术素材权利归乐元素 / Elementa Games 及原权利人所有，不适用本项目的 AGPL 许可（见 [`icons/README.md`](icons/README.md)）。

- [ok-script](https://github.com/ok-oldking/ok-script)
- [ok-script-app](https://github.com/ok-oldking/ok-script-app)
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR)
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)
