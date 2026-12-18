<p align="center">
  <img src="icons/icon.png" width="148" height="148" alt="ok-spa 图标">
</p>
<h1 align="center">ok-spa</h1>

<p align="center">QQ 交流群 <a href="https://qm.qq.com/q/gkZUCKG3x6"><strong>230128311</strong></a></p>

<p align="center"><strong>《白银之城》Windows 桌面自动化助手</strong></p>

<p align="center">
  <a href="https://github.com/yiboTvT/ok-spa/releases/latest"><img src="https://img.shields.io/github/v/release/yiboTvT/ok-spa" alt="GitHub release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0--or--later-blue" alt="License: AGPL-3.0-or-later"></a>
  <a href="https://yibotvt.github.io/docs/getting-started/"><img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?logo=windows&logoColor=white" alt="Windows 10 / 11"></a>
</p>

<p align="center"><a href="README_en.md">English</a> · <strong>简体中文</strong></p>
<p align="center">
  <a href="https://yibotvt.github.io/">官网</a> ·
  <a href="https://yibotvt.github.io/docs/getting-started/">快速开始</a> ·
  <a href="https://github.com/yiboTvT/ok-spa/releases/latest">下载最新版本</a>
</p>

ok-spa 将游戏中的重复操作整理成可以随时暂停和停止的任务。应用在本机运行，通过识别屏幕画面，用鼠标和键盘完成操作。完整的使用指南、任务说明和常见问题都在[官网](https://yibotvt.github.io/)。

> **使用前请留意：** 自动化工具可能违反游戏用户协议并导致账号处罚。部分任务会领取奖励或消耗游戏内资源，请先检查任务设置。项目仍在持续开发，尚未完成所有任务的完整真机长期测试，建议从只读预览或默认关闭的功能开始。

## 功能概览

### 日常与资源

- **日常任务**：在侧栏独立的「日常任务」页按自选顺序运行七个可独立开关、拖动排序的步骤：自动历练（默认关闭）、城市地产普通收益，以及城中漫游、侦探行令、阶段计划的免费奖励（移植自 ok-sp）。默认只读预览，每次运行都会保存报告；启用历练后需关闭只读并选好副本，否则页面会提示补齐设置并禁止启动。可选的 OCR 开幕签到与邮件一键领取章节默认关闭，尚未完成当前客户端的真机校准；所有领取共用失败即锁定守卫。
- **自动历练**：保留独立的手动任务入口和自己的配置，同时也作为日常任务页的第七步运行。选择副本分类和普通副本后（默认「暂未选择」不会运行），任务会自动前往副本、选择最高已解锁难度，并按刷到体力不足、固定完成次数或配置的领奖倍率运行，同时核对账单、倍率与奖励回执。还有下一轮时，在确认上一轮领奖回执后直接点击结算页的「再来一次」，不退出到列表或重新寻路；最后一轮或余额不足时才退出。每场战斗领奖一次计 1 次，单倍或双倍领取都只算 1 次，因此固定次数可填任意 1–99 的整数；双倍领取消耗双倍体力，体力不足以支付下一次所选倍率时不会降级计费。独立入口没有只读模式，启动后会实际消耗体力并领取奖励；日常页中的历练受只读预览约束，默认跳过。它不会选择队伍、购买体力，也不提供周本搭档流程。向前接近目标时 `W` 的按住时长按 0.12／0.22／0.36 秒分级，连续跟随每两步加长一级；每次松开后重新识别，出现提示即停止，丢失目标则回到最短档。目前仅有离线测试，尚未完成真实游戏验证。
- **城市地产收益**：读取普通收益的预告、余额和冷却。默认只查看、不领取，确认读数后可自行开启领取。
- **咖啡工坊**：可从大世界或主菜单自动前往入口并进入营业界面；已在营业界面时直接开始。支持日常、速刷、峰值模式，自动制作饮品、处理小游戏、结算并领取奖励。用更短的轮询和分步稳定间隔跟进界面，同一帧内复用模板匹配结果且新画面立即失效，仍保留开局超时与无响应停止检查。自动靠近接待处时 `W` 的按住时长按 0.12／0.22／0.36 秒分级，目标持续可见时每两步加长一级；每次松开后重新识别，确认入口提示即停止，丢失目标或执行其他动作会回到最短档。不会购买或补充体力。
- **红藤卡牌**：可从大世界或主菜单自动前往入口；已在玩法界面时直接开始并沿用已有进度。自动识别手牌（支持 11/12 张、抬高选牌与选中状态校验）并出牌、弃牌、处理局内商店交易和结算。缩短手牌、选牌、商店与开局等待，出牌后按次数变化或明确换页确认，按钮切换按画面变化确认，不再一律盲等固定时长。同帧复用识别结果并只加载一次模板；仍保留连续两次手牌／余额核对、交易后余额确认，未确认时停止而不会重按。商店卡牌和拉格须由名称与描述交叉确认。默认跳过奖励，不消耗 5 行程，也不会选择「红藤尽头」。出牌与商店策略已与上游 v1.0.14 同步：支持多步模拟规划、两次出牌收尾判断，并优先升级常用牌型。自动靠近入口时 `W` 的按住时长按 0.12／0.22／0.36 秒分级，目标持续可见时每两步加长一级；每次松开后重新识别，确认入口提示即停止，丢失目标或执行其他动作会回到最短档。

### 常驻辅助

- **辅助战斗**：包括自动战斗、自动化解和自动闪避。需要先在游戏内开启简化战斗和进攻辅助。自动战斗默认在新战斗中按一次鼠标中键锁定，再按住左键连击；可在任务设置中更改锁定键或关闭自动锁定。自动化解和自动闪避每 0.04 秒检查一次提示，响应更及时；自动化解会在鼠标当前位置直接右键，不再先移向提示图标。不会移动角色、寻路或释放主动技能。
- **自动登录**：在登录标题界面点击 `CLICK TO START`。
- **自动推进剧情**：默认识别推进提示并点击，缺少可点击提示时发送空格键推进对话。需要自动跳过时，再到任务设置中开启「跳过剧情」；该开关默认关闭，开启后才会点击跳过按钮和确认框。
- **自动收集线索**：在线索收集界面逐个点击当前可见的线索图标，按画面实际数量处理同一线索的多种外观。仍在寻找线索但没有可见线索时，会按住 `S` 短暂移动镜头并等画面稳定后继续识别，右下角的寻找线索操作提示也可作为界面判定。线索全部消失后，自动点击右下角的「结束观察」完成收集，兼容单按钮和「继续观察／结束观察」双按钮布局；连续点击间隔可在任务设置中调整。

## 运行说明

- 所有任务面向简体中文游戏界面和正常显示的 16:9 游戏画面，默认使用 `Pynput`（回退 `PyDirect`）发送真实前台键鼠输入。运行任务时请保持游戏在前台，不要同时手动操作游戏键鼠；常驻触发任务默认开启，不需要的功能可在任务页分别关闭。
- Windows 标题栏会显示 ok-spa 当前是否以管理员身份运行。以普通权限运行时，状态旁会出现「以管理员重启」按钮；确认 Windows 的用户账户控制提示后即可一键切换，取消授权不会关闭应用。
- 默认前台模式下，游戏失去焦点时 ok-spa 会自动暂停任务并释放正按住的键鼠，回到游戏后继续自动运行；暂停期间不会消耗任务等待或识别超时。手动按 `F9` 或界面暂停后，即使切回游戏也会保持暂停，直到你手动恢复；停止操作不受影响。最小化或完全遮挡仍可能导致游戏停止刷新画面，不能代替停止或手动暂停。
- 每次发送输入前，任务会以只读方式确认自身未停止、游戏窗口有效且执行器未暂停；当游戏实际位于前台时，还会确认用户没有按住修饰键或鼠标键。
- 领取类操作在点击前写入本地守卫文件，只有画面确认结果后才清除；无法确认时保留记录并阻止下一次领取。
- 应用界面会跟随语言设置切换。使用简体中文界面时，任务名称、设置说明与选项、参数校验提示、任务结果和运行通知均显示中文；内部配置值、日志以及保存的报告仍保持英文，便于排查问题并兼容已有配置。
- 截图模板匹配先用原始模板按原阈值识别；只有直接匹配不到时，才尝试对偏暗、偏亮画面和轻微缩放更稳健的灰度轮廓匹配。原有模板、点击位置和任务触发条件保持不变。
- 在 Windows 10 2004（build 19041）或更新版本上，如果系统 WinRT 抓屏接口可用，ok-spa 会允许 ok-script 使用 WGC（Windows Graphics Capture）；接口不可用或系统更旧时保留原有抓屏方案和回退路径，实际是否采用仍由 ok-script 的抓屏后端决定。
- 保存的自动截图、点击截图、手动截图、MCP 截图，以及通知外发的图片默认对顶部栏（昵称/货币）、UID/水印和聊天框打马赛克；游戏识别仍使用原始画面。可在设置中关闭或调整区域，但模板采集不会自动打码，运行日志与报告也未被脱敏，分享前请自行检查。
- 「日常任务」的每个步骤会显示验证等级（真机已验证、真机部分验证、仅离线验证、受阻或未登记证据）。仅离线验证的步骤还必须在任务设置或日常页显式开启 `Allow Offline-Verified Actions` 才能实际输入；受阻或未登记证据的步骤始终拒绝执行。该开关不会绕过只读模式、领取守卫或确认逻辑。

任务图标、设置搜索、通知凭据遮蔽、截图隐私遮罩和模板分组等界面说明见官网的[设置与配置](https://yibotvt.github.io/docs/configuration/)；日常步骤的验证等级与放行规则见[日常任务](https://yibotvt.github.io/docs/daily/)。

## 下载与开始

1. 从 [Releases](https://github.com/yiboTvT/ok-spa/releases/latest) 下载最新版 Windows 安装程序或全量压缩包。推荐选择带 `-http-update` 的安装程序，也可以使用原有安装程序或便携包。
2. 推荐安装程序通过 HTTP 获取运行依赖和后续更新，无需在本机安装 Git 或配置 Python 依赖；原有安装程序使用 Git 源，并依赖 Git 与 pip。两种安装程序的入口和卸载项不同，请分别安装到独立目录，不要相互覆盖。便携包请完整解压到有写入权限的目录后再启动；各发布包均已按各自方式提供运行所需的 Python 与依赖。
3. 启动游戏并登录，再打开 ok-spa。应用不会自动启动游戏，也不会主动抢占前台。
4. 按照官网的[快速开始](https://yibotvt.github.io/docs/getting-started/)检查设置并运行第一个任务。

第一次使用建议先花几分钟阅读官网的[任务一览](https://yibotvt.github.io/docs/tasks/)，了解每个任务从哪里启动、会做什么，以及哪些功能会领取奖励或消耗资源。

## 官网与文档

[官网](https://yibotvt.github.io/)提供完整的中英文使用文档，常用入口：

- [官网首页](https://yibotvt.github.io/)：项目介绍与文档总览
- [快速开始](https://yibotvt.github.io/docs/getting-started/)：安装、首次运行、暂停与停止
- [设置与配置](https://yibotvt.github.io/docs/configuration/)：游戏路径、画面与输入、模板分组、版本更新
- [任务一览](https://yibotvt.github.io/docs/tasks/)：全部任务及默认行为
- [常见问题](https://yibotvt.github.io/docs/faq/)：使用疑问、风险说明与反馈方式
- 任务详解：[日常任务与自动历练](https://yibotvt.github.io/docs/daily/) · [城市地产收益](https://yibotvt.github.io/docs/estate/) · [咖啡工坊](https://yibotvt.github.io/docs/coffee/) · [红藤卡牌](https://yibotvt.github.io/docs/cardgame/)
- [开发与发布](https://yibotvt.github.io/docs/development/)：源码运行、测试、模板适配、MCP 调试和发布流程

英文文档位于官网的 [English](https://yibotvt.github.io/en/) 页面，文档源文件在 [`docs/`](docs/)。

## 问题与反馈

遇到问题或有功能建议，可以通过 [GitHub Issues](https://github.com/yiboTvT/ok-spa/issues) 或 [QQ 交流群 230128311](https://qm.qq.com/q/gkZUCKG3x6) 反馈。提交问题时请说明 ok-spa 版本、Windows 版本、游戏分辨率、任务名称和复现步骤，并附上 `logs/` 目录中的相关日志；截图请遮挡 UID、角色名和个人路径。

## 自动更新

独立发布包支持从 GitHub Releases 或 Mirror 酱获取应用内更新，可在「关于」页选择更新源；使用 Mirror 酱下载需要有效的 CDK。带 `-http-update` 的安装版通过 HTTP 下载包更新。发布页提供匹配当前版本的增量补丁时，客户端会优先下载 `*-patch-*.zip`，只替换变更文件；没有匹配补丁或校验失败时自动回退到按需或全量更新。更新包由 `ok-oldking/pyappify` 校验和应用，源码运行不会应用发布包自更新。

源码运行的「关于」页也提供相同的更新源选择、Mirror 酱 CDK 校验和版本检查，方便开发时复现用户看到的更新问题；实际升级仍走源码的 Git 更新流程，不会下载并应用发布包。

## 从源码运行

需要 Python 3.12。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt --no-deps
.\.venv\Scripts\python.exe main_debug.py
```

运行测试、检查文案和严格构建文档：

```powershell
.\.venv\Scripts\python.exe run_tests.py
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

`tools/check.py` 会一起执行上述检查。更多说明见[开发与发布](https://yibotvt.github.io/docs/development/)和 [`AGENTS.md`](AGENTS.md)。

## 许可证与致谢

本项目以 **GNU Affero General Public License v3.0 或更高版本** 开源，详见 [`LICENSE`](LICENSE)。

感谢以下项目与贡献者：

- [ok-script](https://github.com/ok-oldking/ok-script)：自动化框架与任务运行时。
- [ok-script-app](https://github.com/ok-oldking/ok-script-app)：项目模板与桌面应用基础。
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR)：文字识别支持。
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)：界面控件与主题。
- [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto)：咖啡工坊与红藤卡牌的逻辑、策略及素材参考，MIT 许可。
- [Xicheng-Z/ok-sp](https://github.com/Xicheng-Z/ok-sp)：咖啡工坊与红藤卡牌的大世界/主菜单活动导航规则及 51 张 1920×1080 导航识别模板参考。

第三方来源、原始许可和游戏美术素材的权利说明见 [`third_party/`](third_party/) 与 [`icons/README.md`](icons/README.md)。应用图标与游戏素材不适用本项目的 AGPL 许可。
