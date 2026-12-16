# ok-spa

[English](en/index.md)

**[下载 Windows 最新版](https://github.com/yiboTvT/ok-spa/releases/latest) · 交流 QQ 群：517389818**

发布包默认关闭 MCP，源码开发时默认开启。

ok-spa 是面向《白银之城》桌面的自动化助手项目，基于 [ok-script-app](https://github.com/ok-oldking/ok-script-app) 官方模板初始化，使用 [ok-script](https://github.com/ok-oldking/ok-script) 3.0.23 与 Qt 桌面界面。

项目目前处于起步阶段：已具备基础框架并实现了「城市地产收益」「咖啡工坊」「红藤卡牌」「自动登录」「自动跳过剧情」「自动收集线索」「自动战斗」「自动化解」「自动闪避」「声音预警」十个任务。

## 当前进度

- 游戏客户区：16:9 至少 1280×720，16:10 至少 1280×800。默认按 **F9** 启动、暂停或恢复，按 **Ctrl+Alt+F8** 停止。
- 开发期默认启用 MCP；使用 `pyappify.yml` 和 GitHub Actions 打包，更新来自 GitHub Releases。Mirror酱尚未开通，未配置时跳过相关工作流。
- 已注册触发任务 `AutoResolveTask`（自动化解）：常驻轮询中央区域，用右键图标＋「化解」的实机键帽模板识别提示（不再用 OCR），在游戏前台且冷却结束时自动右键；可配置搜索区域、匹配阈值与冷却。
- 已注册触发任务 `AutoDodgeTask`（自动闪避）：常驻轮询中央区域，用 Shift 键帽＋「闪避」的实机模板识别提示，在游戏前台且冷却结束时自动按下 Shift；可配置搜索区域、匹配阈值、按键、按键时长与冷却。
- 已注册触发任务 `AutoBattleTask`（自动战斗）：不寻路、不按移动键；默认 `Auto Lock=False`，只在手动锁定目标并同时识别到简化战斗 HUD 与已锁定准星后长按左键，准星还要通过灰度高通形状确认；打开 `Auto Lock` 后会用实机模板识别可锁定图标并自动按一次锁定键，确认锁定后才长按攻击；锁定准星短暂消失时在 `Lock Loss Grace (s)`（默认 1.5 秒）内继续按住并刷新宽限，但 HUD 消失、超过宽限、失焦或暂停时立即松开；化解/闪避动作后仅在 HUD 仍可见时重新按住并开启新的宽限，不重复按键。
- 已注册触发任务 `AutoLoginTask`（自动登录）：游戏启动后轮询画面，用模板匹配识别登录界面标题（模板 `assets/templates/login_title_1920x1080_735_428.png`），在游戏前台且冷却结束时点击屏幕底部「CLICK TO START」提示进入游戏（默认启用，顶层触发任务）。
- 已注册触发任务 `AutoSkipStoryTask`（自动跳过剧情）：常驻轮询画面，用模板匹配识别剧情右上角的跳过按钮（模板 `assets/templates/skip_button_2304x1440_2158_56.png`），在游戏前台且冷却结束时点击按钮中心跳过剧情；默认启用、位于触发任务列表顶层，可配置匹配阈值与点击冷却。
- 已注册触发任务 `AutoCollectCluesTask`（自动收集线索）：每帧先匹配独立的 `线索收集界面` 模板，确认命中后才在同一帧全屏寻找全部可见线索。`线索`、`线索1`、`线索2` 是同一类线索图标的三个外观样本，每次实际可能有 1～5 个或更多；任务会合并多个样本对同一图标的重复命中，不限制可见线索数量。游戏在前台、界面匹配且至少一个线索可见时才点击，每次冷却后优先选择尚未处理或已超时的可见线索。没有界面标记的普通场景不点击；默认启用、位于触发任务列表顶层，可配置匹配阈值与点击冷却。
- 已注册默认关闭的触发任务 `AudioWarningTask`（声音预警）：用 WASAPI 进程回环只采集游戏进程声音，与 25 段黄色攻击预警录音做移位容错相关匹配；命中只写日志与状态，不发任何键鼠。参考 ok-nte（GPL-3.0）适配采集与匹配，详见[任务](tasks.md)。
- 已注册一次性任务 `AutoEstateTask`（城市地产收益）。该任务默认只读预览，按 1920×1080 的 16:9 基准识别，非 16:9 不输入，领取前写入守卫文件，详见[城市地产收益](estate.md)。
- 已注册一次性任务 `AutoCoffeeTask`（咖啡工坊），支持 `Daily` / `Fast` / `Peak` 三种模式，仅支持简体中文与 16:9 前台；不会购买或补充体力，详见[咖啡工坊](coffee.md)。
- 已注册一次性任务 `AutoCardGameTask`（红藤卡牌），识别己方手牌并按策略推关，`Claim Rewards` 默认关闭，绝不选择「红藤尽头」，详见[红藤卡牌](cardgame.md)。
- 自动战斗、自动化解、自动闪避与声音预警归入「任务 → 触发任务 → 辅助战斗」的折叠分支，四个任务可以分别启用或关闭；自动登录、自动跳过剧情与自动收集线索位于触发任务列表顶层。
- 开发期使用 ok-script 内置 MCP：GUI 默认监听 `127.0.0.1:8765`，约定与命令见 [开发与发布](development.md) 和仓库根目录 `AGENTS.md`；玩家运行任务不依赖 MCP。
- 单元测试覆盖默认配置、区域/参数校验，以及 `tests/images/main.png`（真实 OCR 识别「商城」）、`tests/images/resolve_prompt.png`（命中「化解」并触发右键）、`tests/images/dodge_prompt.png`（命中「闪避」并按下 Shift）、`tests/images/login_screen.png`（模板匹配命中登录界面标题）与 `tests/images/skip_story_screen.png`（模板匹配命中剧情跳过按钮，缩至 1280×800 仍命中）。`tests/TestAutoCollectCluesTask.py` 另验证界面标记门控、单个与五个可见线索的逐个点击、跨模板重复命中去重、已点图标停留时先点其它线索、离开界面后的记忆重置、无可见线索不点击、失焦保护，以及 `ok_templates/6.png` 在原始与 1280×800 尺寸均识别出三个独立线索、合成的一/五个真实图标画面计数正确、`0.png` 至 `5.png` 六张负例全部拒绝。
- 尚未接入完整的日常、地牢等真实游戏流程；模板匹配已用于自动登录、自动跳过剧情与自动收集线索（均为标注或真实截图离线验证，真机触发点击待实测），地产、咖啡工坊与红藤卡牌仍需当前版本的真机验证，声音预警仅在四段录制上离线验证且仍是只记录不输入的影子模式。已确认 PC 客户端进程 `SilverPalaceClient-Win64-Shipping.exe`、窗口类 `UnrealWindow`、客户区 `2304x1440`。项目名已确定为 `ok-spa`，应用图标使用项目提供的成品图。

## 目录结构

```text
main.py / main_debug.py    程序入口（普通 / Debug 模式）
web_main*.py               ok-script 3 的桌面兼容入口
src/config.py              应用配置（运行目标、分辨率、OCR、任务注册、MCP、更新源）
src/globals.py             全局对象
src/tasks/MyBaseTask.py    任务公共基类
src/tasks/GameTriggerTask.py 触发任务公共基类（开关不切窗口）
src/tasks/AutoResolveTask.py 触发任务：自动化解
src/tasks/AutoDodgeTask.py   触发任务：自动闪避
src/tasks/AutoLoginTask.py   触发任务：自动登录
src/tasks/AutoSkipStoryTask.py 触发任务：自动跳过剧情
src/tasks/AutoCollectCluesTask.py 触发任务：自动收集线索
src/tasks/AudioWarningTask.py 触发任务：声音预警（影子模式）
src/tasks/AutoEstateTask.py  一次性任务：城市地产收益
src/tasks/AutoCoffeeTask.py  一次性任务：咖啡工坊
src/tasks/AutoCardGameTask.py 一次性任务：红藤卡牌
src/coffee/                咖啡工坊识别、状态机与 ok-script 适配
src/cardgame/              红藤卡牌识别、策略、状态机与适配
assets/templates/           模板匹配资源（自动登录、剧情跳过、线索收集界面与线索图标模板）
assets/coffee/              咖啡工坊界面识别素材
assets/cardgame/            红藤卡牌牌面字形模板
assets/audio/               黄色攻击预警音频模板
src/audio_warning.py        声音预警匹配器与监听线程
src/audio_capture/          进程音频回环采集（适配自 ok-nte）
src/estate.py / estate_reader.py / estate_guard.py  地产收益的状态机、OCR 读取与领取守卫
tests/TestMain.py          单元测试（含 tests/images/ 测试图）
i18n/                      中英文任务与配置翻译（.po 源文件 + .mo 编译产物）
docs/                      中英文文档
mkdocs.yml                 文档站点配置
icons/                     应用图标（使用项目提供的成品图）
tools/make_icon.py         由原始素材生成 icon.png / icon.ico 的脚本
tools/mcp_call.py          本地 MCP 客户端（开发期）
tools/check.py             一键检查脚本（单测 + i18n + 文档严格构建）
AGENTS.md                  给 AI 编码代理的开发约定
pyappify.yml               Windows 独立包与 GitHub Releases 更新源配置
.github/workflows/         测试、文档、打包发布与 Mirror酱工作流
```

## 快速开始

见[快速开始](getting-started.md)；配置项说明见[应用配置](configuration.md)；任务实现与测试见[任务开发](tasks.md)；地产收益流程与安全守卫见[城市地产收益](estate.md)；咖啡工坊与红藤卡牌的流程及限制见[咖啡工坊](coffee.md)、[红藤卡牌](cardgame.md)；MCP 开发约定、打包发布与自动更新见[开发与发布](development.md)。

## 后续方向

1. 真实游戏截图与文字识别：`exe` 已配置，WGC 抓帧已在真实游戏上验证可用（2304x1440 连续帧有变化）；自动化解与自动闪避已改为实机键帽图标模板识别（不再依赖 OCR），OCR 保留用于地产收益的数值识别，模板匹配还用于自动登录、自动跳过剧情、自动收集线索与战斗目标识别，详见[应用配置](configuration.md)。
2. 用真机截图收集模板素材与坐标标定，再逐步实现具体日常流程。
3. 输入方式实测：`WGC` 抓屏可用；`PostMessage` 等窗口消息点击对此游戏无效（只有悬停态、不会触发点击），前台真实输入 `Pynput`/`PyDirect` 已验证可用，故只保留这两种前台输入、默认 `Pynput`。当前按前台点击使用：操作期间游戏会切到前台并占用真实鼠标。
4. 仓库位于 <https://github.com/yiboTvT/ok-spa>；打包发布与 GitHub Releases 自动更新已配置，推送 `v*` tag 即可触发（源码运行不会自更新）。Mirror酱待申请 RID 与上传 token 后按[开发与发布](development.md)接入。

## 许可

本项目以 GNU Affero General Public License v3.0 或更高版本（AGPL-3.0-or-later）开源，详见仓库根目录的 `LICENSE`。应用图标使用项目提供的成品图，游戏美术素材权利归原权利人所有，不适用本项目的 AGPL 许可，详见 `icons/README.md`。

## 致谢

- [ok-script](https://github.com/ok-oldking/ok-script)：自动化框架。
- [ok-script-app](https://github.com/ok-oldking/ok-script-app)：项目模板与桌面应用基础。
- [OnnxOCR](https://github.com/ok-oldking/OnnxOCR)：OCR 文字识别支持。
- [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)：桌面界面控件与主题。
- [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto)：咖啡工坊与红藤卡牌的任务逻辑、策略、界面识别及素材参考。
- [SilverPalaceQuickLaunch](https://github.com/WGecy/SilverPalaceQuickLaunch)：免启动器快速启动的启动握手研究与实现参考。

感谢所有反馈问题、提供建议和分享游戏样本的朋友。
