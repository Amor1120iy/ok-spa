# ok-spa

[English](en/index.md)

**[下载 Windows 最新版](https://github.com/yiboTvT/ok-spa/releases/latest) · 交流 QQ 群：517389818**

发布包默认关闭 MCP，源码开发时默认开启。

ok-spa 是面向《白银之城》桌面的自动化助手项目，基于 [ok-script-app](https://github.com/ok-oldking/ok-script-app) 官方模板初始化，使用 [ok-script](https://github.com/ok-oldking/ok-script) 3.0.23 与 Qt 桌面界面。

项目目前处于起步阶段：已具备基础框架并实现了「画面文字扫描」「自动化解」「自动闪避」三个任务。

## 当前进度

- 仓库由官方模板初始化，演示任务与占位素材已移除；已接入 16:10 分辨率约束（不低于 1280x800）、默认开启的开发期 MCP、`pyappify.yml` + GitHub Actions 打包发布与 GitHub Releases 自动更新。Mirror酱尚未开通（缺少 RID 与上传 token），相关工作流在未配置时自动跳过。
- 已注册一次性任务 `ScreenReadTask`（画面文字扫描）：对当前帧指定相对区域做 OCR，输出识别到的文字、数量、坐标与置信度，并可选保存带识别框的截图。
- 已注册触发任务 `AutoResolveTask`（自动化解）：常驻轮询画面，识别到敌人攻击的「化解」提示时，在游戏前台条件下自动点击鼠标右键（带冷却，可配置识别区域、提示词与置信度）。
- 已注册触发任务 `AutoDodgeTask`（自动闪避）：常驻轮询画面，识别到敌人攻击的「闪避」提示时，在游戏前台条件下自动按下 Shift 键（带冷却，可配置识别区域、提示词、按键、按键时长与置信度）。
- 自动化解与自动闪避归入「任务 → 触发任务 → 辅助战斗」的折叠分支，两个任务可以分别启用或关闭。
- 开发期使用 ok-script 内置 MCP：GUI 默认监听 `127.0.0.1:8765`，约定与命令见 [开发与发布](development.md) 和仓库根目录 `AGENTS.md`；玩家运行任务不依赖 MCP。
- 单元测试覆盖默认配置、区域/参数校验，以及 `tests/images/main.png`（真实 OCR 识别「商城」）、`tests/images/resolve_prompt.png`（命中「化解」并触发右键）与 `tests/images/dodge_prompt.png`（命中「闪避」并按下 Shift）。
- 尚未接入真实游戏流程（登录、日常、地牢、模板匹配等）；已确认 PC 客户端进程 `SilverPalaceClient-Win64-Shipping.exe`、窗口类 `UnrealWindow`、客户区 `2304x1440`。项目名已确定为 `ok-spa`，应用图标已基于《白银之城》官方 App 图标加工。

## 目录结构

```text
main.py / main_debug.py    程序入口（普通 / Debug 模式）
web_main*.py               ok-script 3 的桌面兼容入口
src/config.py              应用配置（运行目标、分辨率、OCR、任务注册、MCP、更新源）
src/globals.py             全局对象
src/tasks/MyBaseTask.py    任务公共基类
src/tasks/ScreenReadTask.py 首个任务：画面文字扫描
src/tasks/AutoResolveTask.py 触发任务：自动化解
src/tasks/AutoDodgeTask.py   触发任务：自动闪避
tests/TestMain.py          单元测试（含 tests/images/ 测试图）
i18n/                      中英文任务与配置翻译（.po 源文件 + .mo 编译产物）
docs/                      中英文文档
mkdocs.yml                 文档站点配置
icons/                     应用图标（基于《白银之城》官方 App 图标加工）
tools/make_icon.py         由原始素材生成 icon.png / icon.ico 的脚本
tools/mcp_call.py          本地 MCP 客户端（开发期）
tools/check.py             一键检查脚本（单测 + i18n + 文档严格构建）
AGENTS.md                  给 AI 编码代理的开发约定
pyappify.yml               Windows 独立包与 GitHub Releases 更新源配置
.github/workflows/         测试、文档、打包发布与 Mirror酱工作流
```

## 快速开始

见[快速开始](getting-started.md)；配置项说明见[应用配置](configuration.md)；任务实现与测试见[任务开发](tasks.md)；MCP 开发约定、打包发布与自动更新见[开发与发布](development.md)。

## 后续方向

1. 真实游戏截图与文字识别：`exe` 已配置，WGC 抓帧已在真实游戏上验证可用（2304x1440 连续帧有变化）；后续用首期 ScreenReadTask 验证 OCR 识别区域，详见[应用配置](configuration.md)。
2. 用真机截图收集模板素材与坐标标定，再逐步实现具体日常流程。
3. 输入方式实测：`WGC` 抓屏可用；`PostMessage` 等窗口消息点击对此游戏无效（只有悬停态、不会触发点击），前台真实输入 `Pynput`/`PyDirect` 已验证可用，故只保留这两种前台输入、默认 `Pynput`。当前按前台点击使用：操作期间游戏会切到前台并占用真实鼠标。
4. 仓库位于 <https://github.com/yiboTvT/ok-spa>；打包发布与 GitHub Releases 自动更新已配置，推送 `v*` tag 即可触发（源码运行不会自更新）。Mirror酱待申请 RID 与上传 token 后按[开发与发布](development.md)接入。

## 许可

本项目以 GNU Affero General Public License v3.0 或更高版本（AGPL-3.0-or-later）开源，详见仓库根目录的 `LICENSE`。应用图标基于《白银之城》官方 App 图标加工，游戏美术素材权利归原权利人所有，不适用本项目的 AGPL 许可，详见 `icons/README.md`。

## 致谢

- [ok-script](https://github.com/ok-oldking/ok-script)
- [ok-script-app](https://github.com/ok-oldking/ok-script-app)
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR)
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)
