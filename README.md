<img src="icons/icon.png" width="148" alt="ok-spa 图标">

# ok-spa｜白银之城自动化助手（SilverPalace）

[English](README_en.md)

> 📦 **本项目已归档、停止维护（2026-12-17）**：不再更新功能、处理 issue 或 PR。社区已有更完善的同类工具 **[Els00Qan/ok-sp](https://github.com/Els00Qan/ok-sp)**，支持日常一条龙、历练、侦探行令、战斗辅助和小游戏，请移步使用。已发布的版本仍可下载，已发布代码继续遵循 AGPL-3.0-or-later。

面向《白银之城》桌面的非官方自动化助手（开发中）。

**[下载 Windows 最新版](https://github.com/yiboTvT/ok-spa/releases/latest) · 交流 QQ 群：517389818**

首次使用请下载发布页的 `Global` 全量 ZIP，完整解压后运行启动脚本。进入「任务 → 触发任务 → 辅助战斗」可分别开关自动战斗、自动化解和自动闪避；触发任务顶层的「自动登录」「自动跳过剧情」与「自动收集线索」默认启用：识别到登录界面时会自动点击屏幕进入游戏，识别到剧情右上角的跳过按钮时会自动点击跳过，识别到线索收集界面时只点击该界面内的线索标记。

默认按 **F9** 启动、暂停或恢复，按 **Ctrl+Alt+F8** 停止并清空一次性任务队列，保留触发任务开关。切出游戏时，辅助战斗跳过输入。**打开应用只显示 ok-spa 自己的窗口，不会自动启动或前置游戏**；框架的「应用启动时自动启动游戏」开关会在启动时被强制关闭并写回配置。右上角 ok-spa 总开关、F9、自动启动和触发任务的开关都不会主动启动或切换游戏窗口；只有从任务列表启动手动任务时才会把游戏带到前台。
发布包默认关闭 MCP，源码开发时默认开启。

本仓库由官方 [ok-script-app](https://github.com/ok-oldking/ok-script-app) 模板初始化而来，使用 [ok-script](https://github.com/ok-oldking/ok-script) `3.0.23` 与 Qt 桌面界面运行。当前包含基础框架（分辨率约束、开发期 MCP、pyappify 打包与 GitHub Releases 自动更新）和十个业务任务，还不是可用的完整日常助手。

## 当前能做什么

- **自动战斗（AutoBattleTask，触发任务）**：配合游戏内简化战斗自动连招，**不寻路、不按 WASD**。默认「自动锁定」关闭：先在游戏里手动锁定敌人，任务须同时识别到简化战斗 HUD 与已锁定准星后才长按鼠标左键；准星还要通过亮白形状分与灰度高通相关双重确认，避免行走、剧情中的亮物误触发。锁定准星在连招或提示动画中短暂消失时继续按住（`Lock Loss Grace (s)` 默认 1.5 秒，可设 0–10 秒），但简化战斗 HUD 消失会立即释放左键、不享受宽限；持续失锁超过宽限、切出游戏、无画面、暂停、关闭或销毁任务时也会释放，重新识别到准星会刷新宽限且不重复按下。打开「自动锁定」后，同样先确认简化战斗 HUD 可见，再用实机亮圆点模板并检查高亮、对比度、中性色和圆度，识别怪身上的可锁定小圆点并自动按一次锁定键（默认中键，冷却内不连点），确认出现已锁定准星后才开始长按左键自动战斗。自动化解与自动闪避仍各自识别按键图标，并与已按住的长按串行衔接：先松开左键，右键化解或 Shift 闪避，随后仅在 HUD 仍可见时重新按住左键并开启新的失锁宽限，避免只点一下便停住；简化战斗本身要在游戏里开启。16:9 使用实拍的更小锁定白条、化解/闪避键帽和怪身亮点，16:10 旧模板仅作兼容，不能靠拉伸代替新实拍。
- **自动化解（AutoResolveTask，触发任务）**：常驻轮询画面，用实机模板识别中下部战斗提示带的右键图标＋「化解」提示（不再依赖 OCR 文字），在前台且满足冷却时自动右键，图标位置即点击位置；与自动战斗衔接时先松开长按左键、右键后立即重新按住并开启新的失锁宽限。默认搜索带避开上方菜单与退出历练确认弹窗，旧版宽区域配置会自动迁移；搜索区域、匹配阈值、点击冷却均可配置。识别模板按宽高比分库：16:9 使用实拍小键帽，16:10 旧模板仅兼容旧画面。
- **自动闪避（AutoDodgeTask，触发任务）**：常驻轮询画面，用实机模板识别中下部战斗提示带的 Shift 键帽＋「闪避」提示，在前台且满足冷却时自动按下 Shift；与自动战斗衔接时先松开长按左键、闪避后立即重新按住并开启新的失锁宽限。默认搜索带避开上方菜单与退出历练确认弹窗，旧版宽区域配置会自动迁移；按键、按键时长、搜索区域、匹配阈值与冷却均可配置。识别模板按宽高比分库：16:9 使用实拍小键帽，16:10 旧模板仅兼容旧画面。
- **自动登录（AutoLoginTask，触发任务）**：游戏启动后常驻轮询画面，用模板匹配识别登录界面标题（模板名 `login_title`，资源在 `assets/templates/`），在游戏处于前台且冷却结束时点击底部的「CLICK TO START」提示进入游戏。`Match Threshold`（默认 0.8）与 `Click Cooldown (s)`（默认 10 秒）可配置；默认启用，位于触发任务列表顶层，不在「辅助战斗」分支中。
- **自动跳过剧情（AutoSkipStoryTask，触发任务）**：常驻轮询画面（每 0.15 秒检查一次），用模板匹配识别剧情右上角的跳过按钮（模板名 `skip_button` / `skip_button_16x9`，资源在 `assets/templates/`），在游戏处于前台且冷却结束时点击按钮中心；随后识别“剧情梗概”二次确认窗口中的“跳过剧情”按钮（模板名 `skip_story_confirm_button`）并点击确认。点击后移开光标以免悬停高亮干扰后续识别。`Match Threshold`（默认 0.8）与 `Click Cooldown (s)`（默认 1 秒）可配置；默认启用，位于触发任务列表顶层，不在「辅助战斗」分支中。
- **自动收集线索（AutoCollectCluesTask，触发任务）**：常驻轮询画面，先用独立的 `线索收集界面` 模板确认当前确实是线索收集界面，确认后才在整帧里搜索全部可见线索。`线索`、`线索1`、`线索2` 是同一类线索图标的三个外观样本，不是固定只有三个：每次可能有 1～5 个或更多，任务会全屏找出所有实例并合并多个样本对同一图标的重复命中。只有游戏在前台、界面标记命中且至少一个线索可见时才点击；每次冷却后优先点尚未处理或已超时的可见线索，即使刚点过的图标还在淡出也不会挡住其它线索。不会在没有界面标记的普通场景里点击。`Match Threshold`（默认 0.8）与 `Click Cooldown (s)`（默认 1 秒）可配置；默认启用，位于触发任务列表顶层，不在「辅助战斗」分支中。
- 自动战斗、自动化解、自动闪避列在「任务 → 触发任务 → 辅助战斗」的可折叠分支里，各有独立开关；自动登录、自动跳过剧情与自动收集线索是顶层触发任务。
- **一键日常（AutoDailyTask，一次性任务）**：从主界面启动，把可完整自动导航的模块串成日常流程。当前接入**城市地产普通收益**，共用地产的 OCR 状态机与 `configs/estate-guard.json` 失败即锁定守卫，不另建第二份待确认记录；继承只读预览默认值，确认实机读数后关闭 `Read Only (No Claim)` 才会领取。只有模块成功、确认返回主界面且没有未确认守卫才报告成功；每次运行在 `reports/daily/` 原子写入 JSON 报告并只保留最近 30 份。咖啡工坊与红藤卡牌需要先手动进入对应界面，签到／邮件等又缺少本地模板，因此没有假装接入一键流程。详见 [`docs/daily.md`](docs/daily.md)。
- **城市地产收益（AutoEstateTask，一次性任务）**：从主界面进入「城中动向 → 地产 → 城市地产」，OCR 读取一次普通收益的预告、速率、余额与冷却，**默认只读预览不领取**；关闭 `Read Only (No Claim)` 后才会点击「当前可领取」，并核对余额变化与冷却后按 Esc 返回主界面。仅支持简体中文界面与 16:9（以 1920×1080 标定），非 16:9 或游戏不在前台时不输入。领取前写入 `configs/estate-guard.json` 守卫文件，回执未确认时下次运行阻止一切输入，需人工核对余额后删除该文件解锁。详见 [`docs/estate.md`](docs/estate.md)。
- **咖啡工坊（AutoCoffeeTask，一次性任务）**：在游戏内进入工坊后，从任务列表选择「日常 / 速刷 / 峰值」三种 `Mode` 之一，自动识别菜单、顾客需求、营业进度、结算和奖励界面，并在需要时控制火候或奶泡小游戏。仅支持简体中文与 16:9 前台窗口；无论哪种模式都**不会购买或补充体力**，检测到体力不足或补充提示时只取消并停止。长按空格在异常退出时也会释放。详见 [`docs/coffee.md`](docs/coffee.md)。
- **红藤卡牌（AutoCardGameTask，一次性任务）**：在卡牌玩法界面启动，识别己方手牌与花色点数，用上游评分策略决定出牌、弃牌和局内商店交易，失败后按上限重试并切换角色与难度。已同步上游 v1.0.13 的十张手牌识别、手牌张数/置信度与动作校验、目标分独立复核，以及商店显示价核对与到账余额确认。仅支持简体中文与 16:9 前台窗口；`Claim Rewards` 默认关闭（跳过奖励、不消耗 5 行程），打开后每次领奖消耗行程；遇到体力不足或补充提示只取消并停止，**绝不会选择「红藤尽头」**。进度保存在 `configs/cardgame/`，停止后删除 `state.json` 与 `character.json` 可重新开始。详见 [`docs/cardgame.md`](docs/cardgame.md)。
- **模板管理与分组**：ok-script 原生的「模板」页新增分组栏，可新建、重命名和删除分组，并把选中模板移入分组或移出分组。新建分组后页面会自动切到该组，接着截图会直接归入这个组，便于把新采集的 16:9 画面按战斗、登录、剧情等用途归档。分组保存在 `ok_templates/template_groups.json` 旁车文件，不改动 COCO 标注或模板图片；模板支持搜索与分组组合筛选。详见 [`docs/configuration.md`](docs/configuration.md#模板管理与分组)。
- Qt 界面、Debug 日志、中英文 i18n、单元测试（含 `tests/images/main.png` 的真实 OCR 测试）已可运行。

## 基础能力与限制

- 目标窗口：`src/config.py` 已填写进程名 `SilverPalaceClient-Win64-Shipping.exe`、窗口类 `UnrealWindow`，启动后自动定位游戏窗口。
- 启动游戏：用户明确启动游戏或启动需要它的手动任务时，会走内置快速启动（复现官方启动器写入的共享内存令牌，绕过启动器），不再直接拉起会被几秒内退出的游戏进程；找不到游戏时请在「设置 → Game Launch → Game Path」填写路径，详见 [`docs/configuration.md`](docs/configuration.md)。打开应用或按右上角 ok-spa 总开关的无任务启动不会拉起或前置游戏。检测到游戏进程仍在后台运行（例如窗口被最小化后识别不到）时，手动启动游戏不会重复开进程，而是恢复并前置已有游戏窗口。
- 自动启动总开关：首次识别到可用的游戏窗口，或窗口从最小化/屏外恢复时，如果右上角 ok-spa 总开关处于暂停，会自动按下启动（与手动点击相同）；开关为「设置 → Game Launch → Auto Start When Game Window Is Ready」，默认开启。手动暂停后窗口一直可用时不会被撤销。
- 游戏客户区：16:9 至少 1280×720，16:10 至少 1280×800。已用 2304×1296 真实 16:9 截图做离线识别验证（含 1080p/720p 缩放）；16:10 保留兼容。整场真机端到端操作尚未验证。
- 输入与抓帧：真机已验证 WGC 后台抓帧可用、`Pynput`/`PyDirect` 前台真实输入可用；`PostMessage`/`Genshin` 窗口消息点击对《白银之城》无效（仅悬停）。当前只配置前台点击：从任务列表启动手动任务成功后会自动把游戏窗口带到前台，操作时游戏会占用真实鼠标；右上角 ok-spa 总开关、F9 和自动启动只恢复执行器，不会主动切换窗口。应用需以正常完整性（中/高）启动。
- 开发期 MCP：`src/config.py` 默认开启 ok-script 内置 MCP（仅 `127.0.0.1`，token 与日志位于 `logs/mcp/`），开发代理按 [`AGENTS.md`](AGENTS.md) 约定使用 `tools/mcp_call.py` 做真机截图/OCR 探测和任务热重载；玩家运行任务不依赖 MCP。
- 打包与更新：`pyappify.yml` 配置 Windows 独立包和 GitHub Releases 更新源；`.github/workflows/build.yml` 在推送 `v*` tag 时跑测试、打包并发布 Release（`package_update: true`），客户端自动更新。源码运行不会自更新。可在关于页的 App update 卡片里找到 GitHub Mirror 输入框，填写镜像前缀（如 `https://gh-proxy.com/`）或含 `{url}` 的模板，让应用内更新下载走 GitHub 镜像站，留空直连；版本列表查询仍走 `api.github.com`。Mirror酱尚未开通（无 RID/上传 token），上传工作流在未配置时自动跳过，接入步骤见 [`docs/development.md`](docs/development.md)。
- 品牌与图标：正式名 `ok-spa`，图标使用项目提供的成品图（见 [`icons/README.md`](icons/README.md)）。
- 尚未实现：完整的日常与战斗链路；自动登录、自动跳过剧情、自动收集线索、自动战斗、自动化解与自动闪避已用标注或实拍截图验证识别，但尚未在真实游戏画面完成整场自动操作；地产、咖啡工坊与红藤卡牌目前只有离线单元测试，尚未用当前游戏版本完成真机端到端验证。模板自带的演示任务与调试用的任务已删除。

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

- 游戏会自动按进程名定位；在界面里运行一次性任务「一键日常 / Daily Automation」「城市地产收益 / City Estate Income」「咖啡工坊 / Coffee Workshop」或「红藤卡牌 / Redvine Card Game」。在任务页选择「触发任务」，「自动登录」「自动跳过剧情」与「自动收集线索」在顶层（默认启用，分别识别到登录界面、剧情跳过按钮或线索收集界面时点击；收集线索前必须同时看到界面标记与线索图标）；展开「辅助战斗」即可分别开关「自动战斗」「自动化解」「自动闪避」（三者默认启用，游戏在前台时自动生效）。需要点击/按键的任务会使用 `Pynput`/`PyDirect` 前台真实输入，操作期间游戏会位于前台；一次性前台任务请勿同时启动。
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
- 应用启动时不会自动创建或更新快捷方式：`src/shortcut_policy.py` 会在每次启动时把 ok-script 的两个快捷方式开关强制关闭并写回配置，因此不会出现脚本生成的 `ok-spa (Admin)` 快捷方式。需要创建或刷新快捷方式时，手动运行上面的脚本即可。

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
- [docs/daily.md](docs/daily.md)：一键日常的模块范围、成功条件、安全守卫与报告
- [docs/estate.md](docs/estate.md)：城市地产收益的流程、安全守卫与限制
- [docs/coffee.md](docs/coffee.md)：咖啡工坊的模式、操作流程与限制
- [docs/cardgame.md](docs/cardgame.md)：红藤卡牌的配置、策略与进度保存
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
src/tasks/GameTriggerTask.py 触发任务基类（开关不切窗口）
src/tasks/AutoResolveTask.py 触发任务：自动化解
src/tasks/AutoDodgeTask.py   触发任务：自动闪避
src/tasks/AutoLoginTask.py   触发任务：自动登录
src/tasks/AutoSkipStoryTask.py 触发任务：自动跳过剧情
src/tasks/AutoCollectCluesTask.py 触发任务：自动收集线索
src/tasks/AutoEstateTask.py  一次性任务：城市地产收益
src/tasks/AutoCoffeeTask.py  一次性任务：咖啡工坊
src/tasks/AutoCardGameTask.py 一次性任务：红藤卡牌
src/coffee/                  咖啡工坊识别、状态机与 ok-script 适配
src/cardgame/                红藤卡牌识别、策略、状态机与适配
assets/templates/            模板匹配资源（自动登录、剧情跳过、线索收集界面与线索图标模板）
assets/coffee/               咖啡工坊界面识别素材
assets/cardgame/             红藤卡牌牌面字形模板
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

## 致谢

- [ok-script](https://github.com/ok-oldking/ok-script)：自动化框架。
- [ok-script-app](https://github.com/ok-oldking/ok-script-app)：项目模板与桌面应用基础。
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR)：OCR 文字识别支持。
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)：桌面界面控件与主题。
- [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto)：咖啡工坊与红藤卡牌的任务逻辑、策略、界面识别及素材参考。
- [SilverPalaceQuickLaunch](https://github.com/WGecy/SilverPalaceQuickLaunch)：免启动器快速启动的启动握手研究与实现参考。

感谢所有反馈问题、提供建议和分享游戏样本的朋友。

## 开源许可

Copyright (C) 2026 yiboTvT

本项目以 **GNU Affero General Public License v3.0 或更高版本（AGPL-3.0-or-later）** 开源，详见 [LICENSE](LICENSE)。

底层依赖涉及 ok-script（Apache-2.0 + Commons Clause 附加条款）、onnxocr-ppocrv6、ok-pyside-minimal 等，使用与再发布时请遵守各自许可。应用图标使用项目提供的成品图，游戏美术素材权利归乐元素 / Elementa Games 及原权利人所有，不适用本项目的 AGPL 许可（见 [`icons/README.md`](icons/README.md)）。

从上游参考或移植的代码、素材及其原始许可保留在 `third_party/`：

- [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto)（MIT）：咖啡工坊与红藤卡牌的任务逻辑、策略和识别素材，许可原文见 [`third_party/silverpalace-auto/LICENSE`](third_party/silverpalace-auto/LICENSE)。
- [SilverPalaceQuickLaunch](https://github.com/WGecy/SilverPalaceQuickLaunch)（MIT）：免启动器快速启动的启动握手方案参考，许可原文见 [`third_party/SilverPalaceQuickLaunch/LICENSE`](third_party/SilverPalaceQuickLaunch/LICENSE)。
