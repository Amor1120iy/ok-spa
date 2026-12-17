<img src="icons/icon.png" width="148" alt="ok-spa 图标">

# ok-spa

**《白银之城》Windows 桌面自动化助手**

[中文文档](https://yibotvt.github.io/ok-spa/) · [English](README_en.md) · [下载最新版本](https://github.com/yiboTvT/ok-spa/releases/latest)

ok-spa 基于 ok-script 3，把游戏里的重复操作整理成可暂停、可控制的任务，在本机完成画面识别和鼠标键盘操作。

> **使用前请了解：** 自动化可能违反游戏用户协议并导致账号处罚。部分任务会领取奖励、消耗游戏内资源或行程，请先确认任务设置。项目仍在持续开发，现有任务主要经过离线截图和模拟输入验证，尚未完成所有任务的真实游戏整场测试。

## 能做什么

**日常与资源**

- **一键日常**：从主界面启动，目前只串起城市地产的普通收益。默认沿用只读预览，每次运行保存报告。
- **城市地产收益**：识别普通收益的预告、余额和冷却；默认只预览，确认读数后可改为实际领取。
- **咖啡工坊**：进入营业界面后启动，支持日常、速刷、峰值三种模式，自动处理制作、小游戏、结算和奖励。不会购买或补充体力。
- **红藤卡牌**：进入玩法界面后启动，自动识别手牌、出牌、弃牌、局内商店交易与重试。默认跳过奖励，不消耗 5 行程；不会选择「红藤尽头」。

**常驻辅助**

- **辅助战斗**：自动战斗、自动化解、自动闪避。需要在游戏内开启简化战斗和进攻辅助；不移动、不寻路，也不自动释放主动技能。
- **自动登录**：在登录标题界面点击 `CLICK TO START`。
- **自动跳过剧情**：识别跳过按钮并确认「跳过剧情」。开启后会错过剧情内容。
- **自动收集线索**：在线索收集界面逐个点击当前可见的线索，支持同一线索的多种图标外观，不预设固定数量。

所有任务面向简体中文界面和前台 16:9 画面。常驻触发任务默认开启，不需要的可以在任务页分别关闭。

## 下载与开始

1. 从 [Releases](https://github.com/yiboTvT/ok-spa/releases/latest) 下载最新版 Windows 安装包或全量压缩包。
2. 安装程序按向导运行；压缩包请完整解压后再启动。发布包已包含所需运行环境。
3. 启动游戏并登录，再打开 ok-spa。应用不会自动启动游戏，也不会抢占前台。
4. 根据[快速开始](https://yibotvt.github.io/ok-spa/getting-started/)检查设置并运行第一个任务。第一次建议从只读预览或默认关闭的功能开始。

使用前请花几分钟阅读[任务一览](https://yibotvt.github.io/ok-spa/tasks/)，了解每个任务何时操作、会消耗什么，以及何时停止。

## 文档

- [快速开始](https://yibotvt.github.io/ok-spa/getting-started/)：安装、首次运行、快捷键与暂停停止
- [设置与应用配置](https://yibotvt.github.io/ok-spa/configuration/)：游戏路径、画面比例、模板分组、更新镜像
- [任务一览](https://yibotvt.github.io/ok-spa/tasks/)：全部任务、默认设置与风险
- [一键日常](https://yibotvt.github.io/ok-spa/daily/) · [城市地产收益](https://yibotvt.github.io/ok-spa/estate/) · [咖啡工坊](https://yibotvt.github.io/ok-spa/coffee/) · [红藤卡牌](https://yibotvt.github.io/ok-spa/cardgame/)
- [开发与发布](https://yibotvt.github.io/ok-spa/development/)：源码运行、测试、模板标定、MCP 调试和发布

英文文档位于 [English](https://yibotvt.github.io/ok-spa/en/)，文档源文件在 [`docs/`](docs/)。

## 从源码运行

需要 Python 3.12。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt --no-deps
.\.venv\Scripts\python.exe main_debug.py
```

测试、文案与文档检查：

```powershell
.\.venv\Scripts\python.exe run_tests.py
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

`tools/check.py` 会一起执行上述检查。更多说明见[开发与发布](docs/development.md)与 [`AGENTS.md`](AGENTS.md)。

## 许可证与致谢

本项目以 **GNU Affero General Public License v3.0 或更高版本** 开源，详见 [`LICENSE`](LICENSE)。

感谢以下项目与贡献者：

- [ok-script](https://github.com/ok-oldking/ok-script)：自动化框架与任务运行时。
- [ok-script-app](https://github.com/ok-oldking/ok-script-app)：项目模板与桌面应用基础。
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR)：文字识别支持。
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)：界面控件与主题。
- [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto)：咖啡工坊与红藤卡牌的逻辑、策略及素材参考，MIT 许可。
- [SilverPalaceQuickLaunch](https://github.com/WGecy/SilverPalaceQuickLaunch)：快速启动握手方案参考，MIT 许可。

第三方来源、原始许可和游戏美术素材的权利说明见 [`third_party/`](third_party/) 与 [`icons/README.md`](icons/README.md)。应用图标与游戏素材不适用本项目的 AGPL 许可。
