# 任务开发

当前仓库有十个业务任务：一次性任务 `AutoEstateTask`（城市地产收益）、`AutoCoffeeTask`（咖啡工坊）、`AutoCardGameTask`（红藤卡牌）与七个触发任务 `AutoLoginTask`（自动登录）、`AutoSkipStoryTask`（自动跳过剧情）、`AutoCollectCluesTask`（自动收集线索）、`AutoBattleTask`（自动战斗）、`AutoResolveTask`（自动化解）、`AutoDodgeTask`（自动闪避）、`AudioWarningTask`（声音预警）。

## 城市地产收益（AutoEstateTask）

一次性任务：从主界面经「城中动向 → 地产」进入城市地产，读取一次普通收益，默认只读预览，显式关闭只读后才领取，核对回执后按 Esc 返回主界面。识别与点击按 1920×1080 的 16:9 基准标定（支持等比缩放），非 16:9 或简体中文以外的界面会在输入前停止。领取前先写入 `configs/estate-guard.json` 守卫文件，未确认回执时下次运行拒绝一切输入，需人工核对余额后删除该文件解锁。完整的配置、状态码与安全说明见[城市地产收益](estate.md)。

测试：`tests/TestEstate.py`（状态机与回执核验）、`tests/TestEstateGuard.py`（守卫持久化与 fail closed）、`tests/TestEstateReader.py`（比例、数字唯一性、里程碑重排帧）、`tests/TestAutoEstateTask.py`（任务级保护与校验）。

## 咖啡工坊（AutoCoffeeTask）

一次性前台任务，从上游 [silverpalace-auto](https://github.com/Gloaming02/silverpalace-auto) 移植界面识别、营业状态机和小游戏控制，在游戏内进入工坊后自动接待、制作、结算和领奖。`Mode` 支持 `Daily`（逐个完成未满星日常）、`Fast`（5 杯后退出结算并循环到体力不足）和 `Peak`（循环峰值营业）；仅支持简体中文与 16:9，失焦、暂停或抓帧失败时停止输入。任何模式都不会购买或补充体力，检测到相关提示只取消并停止；长按空格在 `finally` 中释放。配置、流程、代码结构及离线测试见[咖啡工坊](coffee.md)。

测试：`tests/TestCoffeeFeature.py`（识别、状态机、三种模式、超时与按键释放）与 `tests/TestCoffeeTask.py`（注册、配置、适配层守卫、日志与文案）。

## 红藤卡牌（AutoCardGameTask）

一次性前台任务，移植上游的牌面识别、评分策略、商店决策与推关状态机。它从 1080×1920 竖屏帧中识别己方花色与点数，按目标分选择出牌、弃牌和局内交易，失败后重试并推进角色与难度。`Claim Rewards` 默认 `False`（跳过奖励）；打开后每次领奖消耗 5 行程。遇到体力不足或补充提示只取消并停止，绝不会选择「红藤尽头」。进度原子写入 `configs/cardgame/state.json` 与 `character.json`，删除两文件即可重新开始。配置、流程、代码结构及离线测试见[红藤卡牌](cardgame.md)。

测试：`tests/TestCardRecog.py`、`tests/TestCardStrategy.py`（识别与决策）、`tests/TestCardGameRunner.py`（推关状态机与安全边界）、`tests/TestCardGameTask.py`（注册、配置、适配层、OCR 清洗、脱敏与文案）。

## 自动登录（AutoLoginTask，触发任务）

`src/tasks/AutoLoginTask.py` 继承 `TriggerTask`；游戏启动后常驻轮询画面，用模板匹配识别登录界面标题，在游戏窗口处于前台且冷却结束时点击屏幕底部「CLICK TO START」提示进入游戏。模板由 `ok_templates/` 的真实登录截图标注、导出到 `assets/templates/login_title_1920x1080_735_428.png`（1920×1080 基准，检测框 `735,428,422,137`），通过 `src/config.py` 的 `template_matching.template_folder = assets/templates` 加载。未设置 `trigger_branch`，因此显示在触发任务列表顶层。

### 配置项

| 配置键 | 默认值 | 说明 |
| --- | --- | --- |
| `_enabled` | `True` | 是否启用该触发任务（默认启用） |
| `Match Threshold` | `0.8` | 判定为登录界面所需的最低模板匹配置信度（0-1） |
| `Click Cooldown (s)` | `10` | 两次自动登录点击之间的最小间隔（秒），0-60 |

校验规则：`Match Threshold` 是 0-1 数字，`Click Cooldown (s)` 是 0-60 数字，均拒绝布尔值与字符串。

### 执行逻辑

1. 框架按 `trigger_interval = 1.0` 秒调度 `run()`。
2. 距上次点击不足 `Click Cooldown (s)` 返回 `False`；游戏窗口不在前台返回 `False`。
3. 调用 `self.find_one("login_title", threshold=...)` 在 `assets/templates` 中查找模板；未匹配返回 `False`。
4. 命中后再次确认前台（匹配期间失焦则丢弃结果且不计冷却），调用 `self.click_relative(0.5, 0.705, after_sleep=0.1)` 点击底部「CLICK TO START」提示（`LOGIN_CLICK_POINT`，取自登录截图 OCR 框 `742,744,1172,778` 的中心），记录 `Last Match`，日志提示（`notify=True`）并返回 `True`。
5. 若登录界面停留超过冷却，会再次点击；每两次点击至少间隔冷却时间，避免连点。

模板目前只按 1920×1080 的登录截图导出；16:9 到 16:10 的简单拉伸匹配尚未验证，切换分辨率后需要在真实登录画面重新校准并导出模板。

### 测试

`tests/TestAutoLoginTask.py`（普通 `unittest`，不依赖真实游戏）验证：

- 已注册为默认启用的顶层 `TriggerTask`，且 `template_matching` 配置存在；
- 中文 `ok.mo` 能翻译任务名、描述、配置说明；
- 配置项默认值与校验；
- 模板匹配命中后点击一次并进入冷却；无匹配、非前台不点击；匹配期间失焦不点击；
- 真实 `FeatureSet` 读取 `assets/templates`，在 `tests/images/login_screen.png`（复制的 `ok_templates/0.png`）上以 0.99+ 置信度命中 `login_title`。

## 自动跳过剧情（AutoSkipStoryTask，触发任务）

`src/tasks/AutoSkipStoryTask.py` 继承 `GameTriggerTask`，是默认启用的顶层触发任务（不设置 `trigger_branch`）。它常驻轮询画面，用模板匹配识别剧情右上角的跳过按钮，在游戏窗口处于前台且冷却结束时点击按钮中心跳过剧情。模板按画面宽高比分库：16:9 使用从 `ok_templates/11.png`（2304×1296 实拍）标注导出的 `skip_button_16x9_2304x1296_2164_64.png`（检测框 `2164,64,87,61`）；历史 16:10 保留原 `skip_button`（`ok_templates/5.png` 的 `2158,56,102,84`，2304×1440）。两者都通过 `template_matching.template_folder = assets/templates` 加载；当前宽高比命中的模板优先，没有命中时仍检查另一库以兼容旧素材。模板带有标注位置，框架只在标注附近的小区域搜索，并不是整幅画面无约束匹配。

### 配置项

| 配置键 | 默认值 | 说明 |
| --- | --- | --- |
| `_enabled` | `True` | 是否启用该触发任务（默认启用） |
| `Match Threshold` | `0.8` | 判定为剧情跳过按钮所需的最低模板匹配置信度（0-1） |
| `Click Cooldown (s)` | `1.0` | 两次自动跳过点击之间的最小间隔（秒），0-60 |

校验规则：`Match Threshold` 是 0-1 数字，`Click Cooldown (s)` 是 0-60 数字，均拒绝布尔值与字符串。

### 执行逻辑

1. 框架按 `trigger_interval = 0.5` 秒调度 `run()`。
2. 距上次点击不足 `Click Cooldown (s)` 或游戏窗口不在前台时返回 `False`。
3. 按当前帧宽高比选出的模板库逐张在小区域查找跳过按钮，并取置信度更高的命中；当前宽高比的库没有命中时再检查兼容库，两者都未匹配返回 `False`。
4. 命中后再次确认前台（匹配期间失焦则丢弃结果且不计冷却），调用 `self.click_box(box, after_sleep=0.1)` 点击按钮中心，记录 `Last Match` 与点击冷却，写日志提示并返回 `True`。
5. 若跳过按钮仍停留超过冷却，会再次点击；每两次点击至少间隔冷却时间，避免连点。

实拍 16:9 模板已把提示带中的键帽图标缩到更小、更紧凑；原生 1920×1080 与 1280×720 离线测试均命中新模板，不是拉伸 16:10 得到。历史 16:10 模板及其测试保留，但只用于兼容旧画面。

### 测试

`tests/TestAutoSkipStoryTask.py`（普通 `unittest`，不依赖真实游戏）验证：

- 已注册为默认启用的顶层 `TriggerTask`，且 `template_matching` 配置存在；
- 中文 `ok.mo` 能翻译任务名、描述与配置说明；
- 默认配置与阈值、冷却校验；
- 模板命中后点击按钮一次并进入冷却；无匹配、非前台不点击；匹配期间失焦不点击且不计冷却；
- 真实 `FeatureSet` 读取 `assets/templates`：16:9 实拍帧上命中 `skip_button_16x9`，原生 1080p 与 720p 均通过；旧 `ok_templates/5.png` 继续命中历史 `skip_button`；两套模板选择较高置信度结果，且不会把错误宽高比的模板当作命中。

## 自动收集线索（AutoCollectCluesTask，触发任务）

`src/tasks/AutoCollectCluesTask.py` 继承 `ForegroundGuard, GameTriggerTask`，是默认启用的顶层触发任务（不设置 `trigger_branch`）。它只在线索收集界面内工作：每次先匹配独立的界面标记，确认命中后才在同一帧中搜索全部可见线索。`线索`、`线索1`、`线索2` 是同一类线索图标的三个外观样本，不是固定只有三个：每次实际可能有 1、3、5 个或其它数量，任务不设可见线索数量上限。三个样本和界面标记都取自 `ok_templates/6.png` 的人工标注，由官方 `generate_templates` 从 `ok_templates/coco_annotations.json` 导出到临时目录，再仅把需要的四张 PNG 安装到 `assets/templates/`：

| 用途 | 模板名（feature name） | 源标注框（2304×1440） | 导出文件 |
| --- | --- | --- | --- |
| 鉴别当前界面 | `线索收集界面` | `1742,172,218,66` | `assets/templates/线索收集界面_2304x1440_1742_172.png` |
| 线索外观样本 1 | `线索` | `668,1012,108,94` | `assets/templates/线索_2304x1440_668_1012.png` |
| 线索外观样本 2 | `线索1` | `1068,1138,134,98` | `assets/templates/线索1_2304x1440_1068_1138.png` |
| 线索外观样本 3 | `线索2` | `1188,390,116,80` | `assets/templates/线索2_2304x1440_1188_390.png` |

四张都是原始标注截图裁切，未手工修改；`assets/templates/` 里已有的 `login_title` 与 `skip_button` 模板保持不变。模板通过 `template_matching.template_folder = assets/templates` 加载，界面标记与线索图标使用同一阈值。

### 配置项

| 配置键 | 默认值 | 说明 |
| --- | --- | --- |
| `_enabled` | `True` | 是否启用该触发任务（默认启用） |
| `Match Threshold` | `0.8` | 判定为线索收集界面和线索标记所需的最低模板匹配置信度（0-1） |
| `Click Cooldown (s)` | `1.0` | 两次自动点击线索之间的最小间隔（秒），0-60 |

校验规则：`Match Threshold` 是 0-1 数字，`Click Cooldown (s)` 是 0-60 数字，均拒绝布尔值与字符串。

### 执行逻辑

1. 框架按 `trigger_interval = 0.5` 秒调度 `run()`。距上次成功点击不足 `Click Cooldown (s)`、任务未启用或游戏窗口不在前台时直接返回 `False`，不调用识别。
2. 取执行器的同一帧，先在整个画面搜索 `线索收集界面` 标记（`find_one(..., x=0, y=0, to_x=1, to_y=1)`）。未命中说明当前不是线索收集界面（或界面标记被遮挡），清空点击记忆并立即返回 `False`，绝不继续搜索线索或点击；线索图标即使出现在其它界面也不算数。
3. 界面标记命中后，才分别对 `线索`、`线索1`、`线索2` 三个样本在整帧搜索**全部**命中（`find_feature(..., x=0, y=0, to_x=1, to_y=1, limit=0)`），不限制每帧数量。三个样本可能同时命中同一个真实图标，因此先按置信度排序，再合并检测框高度重叠（IoU ≥ 0.3）或归一化中心距离 ≤ 0.025 的重复结果；不同位置的线索即使来自同一个样本也分别保留。没有可见线索时返回 `False`，不点击并清空上一批的记忆。
4. 每次点击后在 `_recent_clicks` 记录该线索的归一化中心与时间。后续检测先跳过近期已经点过的位置，因此即使图标仍在淡出，也会继续选择其它尚未处理的可见线索；记忆只保留 5 秒，图标一直未消失时超时后允许重试，不会因为某次点击未生效而永久跳过。离开界面或界面内已无线索时清空记忆，下次进入可立即重新点击。
5. 从可点击的独立线索中选择排序最靠前的一个（先置信度高，其次靠上、靠左），再次确认游戏仍在前台。匹配期间失焦则丢弃结果，不点击、不记冷却、不记录点击。
6. 调用 `self.click_box(box, after_sleep=0.1)` 点击该图标中心，记录 `Last Match` 为置信度，写日志提示（`notify=True`）并返回 `True`。下一次成功点击至少间隔 `Click Cooldown (s)`；冷却内不重复检测或连点。

模板按 2304×1440 导出。离线验证中，标注原图四个特征的自匹配均以 1.0 置信度命中；同一帧等比缩至 1280×800 后四者仍全部命中（约 0.93–0.98），而 `ok_templates/0.png` 至 `5.png` 六张非线索收集界面截图在阈值 0.8 下对四个模板均无命中。原图全屏搜索时，默认阈值 0.8 三个样本共产生 5 个原始命中（3 个自匹配加 2 个跨样本命中），去重后为 3 个独立线索；阈值 0.65 产生 9 个原始命中，去重后仍为 3 个。1280×800 下原始命中为 6 个（阈值 0.8）或 10 个（阈值 0.65），去重后也都是 3 个。另用真实图标裁切贴到负例背景上构造了 1 个和 5 个可见线索的离线画面，真实 `FeatureSet` 经过去重分别得到 1 和 5 个。这是对标注截图及合成画面的离线验证，不是实时游戏点击验证；若游戏更新界面、图标或分辨率，需要重新标注导出。

### 测试

`tests/TestAutoCollectCluesTask.py`（普通 `unittest`，不依赖真实游戏）验证：

- 已注册为默认启用的顶层 `TriggerTask`，且 `template_matching` 配置存在；
- 中文 `ok.mo` 能翻译任务名、描述与配置说明；
- 默认配置与阈值、冷却校验；
- 无界面标记时不搜索线索、不点击；有界面标记但无线索可见时不点击；只有 1 个线索时只点它一次，冷却内不重复检测，图标仍停留时跳过它，超过重试时限后才重新点击；
- 同一帧有 5 个可见线索时逐个全部点击且每个只点一次，即使图标都没有消失也不会反复点第一个；离开界面会清空记忆，回到界面后同一位置的新线索可再次点击；
- 三个样本对同一图标的 9 个重复命中合并为 3 个独立线索；非前台或无画面不检测；匹配期间失焦不点击且不计冷却、不记录点击；
- 真实 `FeatureSet` 读取 `assets/templates`，在 `ok_templates/6.png` 上以 0.99+ 置信度命中四个模板，缩至 1280×800 后仍全部命中；两个分辨率、阈值 0.8 与 0.65 下全屏去重均为 3 个独立线索；1 个和 5 个真实图标样本的合成画面计数正确，并在 `ok_templates/0.png` 至 `5.png` 上全部拒绝。

## 自动化解（AutoResolveTask，触发任务）

`src/tasks/AutoResolveTask.py` 继承 `TriggerTask`，默认启用、位于「辅助战斗」分组；画面中下部出现右键图标＋「化解」提示时自动右键。识别的是按键图标本身的形状，不再用 OCR 猜文字。默认搜索带只覆盖战斗提示可能出现的位置，排除上方菜单和退出历练确认弹窗的纹章。当前实拍 16:9 战斗提示的键帽更小，任务按实际宽高比选择对应模板库，并保留历史 16:10 库。

### 配置项

| 配置键 | 默认值 | 说明 |
| --- | --- | --- |
| `_enabled` | `True` | 是否启用该触发任务 |
| `Left` | `0.42` | 提示图标搜索区域左上角相对 X（0-1） |
| `Top` | `0.62` | 提示图标搜索区域左上角相对 Y（0-1） |
| `Right` | `0.58` | 提示图标搜索区域右下角相对 X（0-1） |
| `Bottom` | `0.76` | 提示图标搜索区域右下角相对 Y（0-1） |
| `Match Threshold` | `0.60` | 图标形状匹配最低分（0.30-0.99） |
| `Click Cooldown (s)` | `0.8` | 两次自动右键的最小间隔（秒），0-10 |

校验规则：区域必须是 0-1 的数字且 `Left < Right`、`Top < Bottom`；`Match Threshold` 在 0.3-0.99；`Click Cooldown (s)` 在 0-10；数值参数拒绝布尔值。

### 执行逻辑

1. 框架按 `trigger_interval = 0.12` 秒调度 `run()`。
2. 冷却未到或游戏窗口不在前台时返回 `False`。
3. 取当前帧调用 `find_resolve_prompt(frame, threshold=..., region=...)`，它将提示带裁出后缩放到模板库的参考尺寸并转灰度做高斯高通，再与右键＋「化解」图标模板做 `TM_CCOEFF_NORMED` 归一化相关；每个宽高比只测自己的模板库，分数最高者映射回原帧。当前 16:9 实拍库使用较小键帽与匹配的特征带宽/高通半径，历史 16:10 库沿用旧参数。没有命中返回 `False`，常量标题与右侧常驻战斗图例不参与该模板。
4. 命中后再次检查前台，在 `combat_input.prompt_response()` 中执行：如果自动战斗正按住左键，先释放左键，再以图标中心（归一化坐标）调用 `right_click(x, y, after_sleep=0.05)`，记录冷却与 `Last Prompt`，日志提示并返回 `True`；动作结束后（即使动作抛异常）由协调器恢复长按左键。

说明：16:9 模板来自 `ok_templates/7/10/11/12.png` 的实拍标注，保存为 `assets/battle/resolve_*_2304x1296.png`；历史 16:10 模板仍是 `assets/battle/resolve_prompt_2304x1440.png`。两套都随包分发，`Pynput`/`PyDirect` 仍是前台真实输入。

### 测试

- 注册为已启用的 `TriggerTask`，`trigger_interval > 0`，默认配置与区域/阈值/冷却校验（含拒绝布尔值）；
- 16:9 原生 `ok_templates/7.png` 命中右键图标且交付坐标随原图尺寸缩放，720p 下同样命中；技能提示键帽的尺寸明显小于旧 16:10。`11/12.png` 同时命中锁定准星与化解，`13/14.png` 与主界面不产生锁定或提示；`resolve` 与 `dodge` 样本不互相串类；
- 锁定/待锁定、登录/主界面及旧 OCR 截帧全部不误触；缩到 1280×800、JPEG 质量 70、整体变暗 0.65 后仍命中；
- 命中后一次右键；非前台、冷却中不点击；与自动战斗联动按「松开左键 → 右键化解 → 重新按住左键」顺序执行，异常时也恢复长按。

## 自动闪避（AutoDodgeTask，触发任务）

`src/tasks/AutoDodgeTask.py` 继承 `TriggerTask`，默认启用、位于「辅助战斗」分组；画面中下部出现 Shift 键帽＋「闪避」提示时自动按下闪避键。与自动化解一样只识别图标形状，按画面宽高比选择实拍模板库，默认搜索带排除上方菜单和退出历练确认弹窗。

### 配置项

| 配置键 | 默认值 | 说明 |
| --- | --- | --- |
| `_enabled` | `True` | 是否启用该触发任务 |
| `Dodge Key` | `"shift"` | 识别到提示时要按下的按键；单字符或框架支持的键名 |
| `Key Hold (s)` | `0.05` | 按键按下的持续时间（秒），0-1 |
| `Left` | `0.42` | 提示图标搜索区域左上角相对 X（0-1） |
| `Top` | `0.62` | 提示图标搜索区域左上角相对 Y（0-1） |
| `Right` | `0.58` | 提示图标搜索区域右下角相对 X（0-1） |
| `Bottom` | `0.76` | 提示图标搜索区域右下角相对 Y（0-1） |
| `Match Threshold` | `0.60` | 图标形状匹配最低分（0.30-0.99） |
| `Press Cooldown (s)` | `0.8` | 两次自动按键的最小间隔（秒），0-10 |

校验规则：区域、匹配阈值、冷却与按键时长的范围同上；`Dodge Key` 必须是非空字符串且是单字符或 ok-script 支持的命名按键；数值参数拒绝布尔值。

### 执行逻辑

1. 框架按 `trigger_interval = 0.12` 秒调度 `run()`；冷却未到或非前台返回 `False`。
2. 调用 `find_dodge_prompt(frame, threshold=..., region=...)`，按宽高比从 16:9 的实拍小键帽库或历史 16:10 库中选择特征后做高通模板匹配，识别 Shift 键帽＋「闪避」图标；未命中返回 `False`。
3. 命中后再次检查前台，在 `combat_input.prompt_response()` 中通过 `send_key(Dodge Key, down_time=Key Hold, after_sleep=0.05)` 按键，记录冷却与 `Last Prompt`，日志提示并返回 `True`；自动战斗已按住左键时先松开，动作完成或异常后恢复长按。

### 测试

- 注册为已启用的 `TriggerTask`，与自动化解、自动战斗同属 `Combat Assist`；默认配置与全部校验；
- 16:9 原生 `ok_templates/8/9.png` 命中闪避图标并交付正确坐标，720p 下仍命中；不误触右键图标。`13/14.png` 等负帧不产生锁定或技能提示，旧 16:10 库继续通过历史测试；
- 命中后一次 `send_key("shift", down_time=0.05, after_sleep=0.05)`；非前台、冷却中不按键；与自动战斗联动按「松开左键 → 按键闪避 → 重新按住左键」顺序执行。

## 自动战斗（AutoBattleTask，触发任务）

`src/tasks/AutoBattleTask.py` 依赖游戏内「简化战斗」自动连招，**不做寻路、不按任何移动键**。是否开始长按左键由目标锁定状态决定：默认关闭「自动锁定」时，只在玩家手动锁定敌人（出现已锁定准星）后长按左键自动战斗；打开「自动锁定」后，任务会先识别可锁定目标并按下锁定键，确认出现已锁定准星后再长按左键。**长按与自动锁定还要求画面中可见简化战斗 HUD**：右侧固定图例是必需锚点（16:9 还必须同时命中底部玩家状态条左侧静态区域），探索、剧情、登录或菜单中的相似亮物不会触发攻击。默认启用、位于「辅助战斗」分组，`trigger_interval = 0.12` 秒。当前实拍 16:9 中的锁定准星不再是整块白色提示，而是两侧孤立的白色短条；白点模板也随之缩小。任务按画面宽高比选实拍模板库，并保留旧 16:10 形态兼容。

### 配置项

| 配置键 | 默认值 | 说明 |
| --- | --- | --- |
| `_enabled` | `True` | 是否启用自动战斗 |
| `Auto Lock` | `False` | 自动锁定开关。关闭：手动锁定目标后才长按左键攻击；开启：识别到可锁定目标时自动按一次锁定键，确认锁定后才攻击 |
| `Lock Button` | `middle` | 发现待锁定小圆点时按一次的鼠标按键（`left`/`middle`/`right`） |
| `Lock Threshold` | `0.72` | 已锁定白色准星亮白形状的匹配分（0.30-0.99）；达到后还须通过灰度高通轮廓确认与战斗 HUD 门控，才开始或保持长按左键 |
| `Pending Threshold` | `0.60` | 敌人身上中性亮圆点的形状匹配分（0.30-0.99）；仅在开启自动锁定时检查 |
| `Lock Cooldown (s)` | `2.0` | 待锁定圆点持续可见时两次锁定键的最小间隔（0-60 秒） |
| `Lock Loss Grace (s)` | `1.5` | 已按住左键且战斗 HUD 仍可见时，锁定准星短暂漏检仍保持长按的宽限秒数（0-10 秒）；重新识别到准星或提示动作后重新按住会刷新计时；HUD 消失立即释放，不等待宽限 |

已移除旧的 `Move Up/Down/Left/Right Key` 与 `Aim Dead Zone`，不再发送 WASD 或根据准星偏移靠近目标。

### 执行逻辑

1. 每帧先看前台与是否正在响应提示：失焦、收到暂停信号或提示动作进行中时释放左键并返回 `False`。没有可分析画面时也释放旧的长按并进入 `Waiting for Lock`，不会盲按左键。
2. 有帧时先调用 `find_combat_hud` 检查简化战斗 HUD：把画面统一到 2304 宽后取灰度并做高斯高通（σ=2.0），在固定位置 ±12 像素窗口内做归一化相关，所有锚点分数都须达到 0.65。16:9 的 `legend`（右侧战斗图例）与 `status`（底部玩家状态条左侧静态段）缺一不可；旧 16:10 只要求右侧旧版三行图例。HUD 不可见时立即释放已有长按、状态设为 `Waiting for Combat HUD` 并返回 `False`，不再调用准星/圆点识别，也不按自动锁定键，宽限窗口不会覆盖这一判断。HUD 可见后才用 `find_locked_marker` 分析已锁定白色准星：它先按亮白像素的形状精确率/召回率 F1 找候选（16:9 阈值 0.72），再在候选位置 ±8 像素内用灰度高通模板（σ=2.0，归一化相关阈值 0.60）确认轮廓，避免行走或剧情中的亮物仅凭亮白形状误触发。确认已锁定（无论自动锁定开或关，手动锁定也走此分支）后更新 `_last_reticle_at`，确保 `mouse_down(key="left")` 已按下并在后续帧保持，记录目标坐标与状态 `Attacking`，不会重复按锁定键；之后不再做寻路或点击锁定图标。
3. 没有已锁定准星时，如果仍持有左键且距上次确认准星或提示动作后重新按住不足 `Lock Loss Grace (s)`（默认 1.5 秒），直接返回 `True` 保持原长按并维持 `Attacking`，不松开、不重复 `mouse_down`，也不检查待锁定圆点；准星重新出现会刷新宽限。超过宽限或从未按住时才释放左键并进入失锁处理：自动锁定关闭则直接返回 `False` 并进入 `Waiting for Lock`，不检查待锁定圆点、不自动按锁定键；玩家需要先在游戏里手动锁定敌人。自动锁定开启时才用 `find_pending_marker` 找可锁定目标：它按当前宽高比选取实拍亮圆点模板（16:9 第 10、7 帧代表样本，像素模板约 13×13），做高通归一化相关，并为每个候选检查画面中央区域、峰值亮度、近乎无色的灰度中性度、亮斑面积、最大尺寸和填充率等，排除橙色界面图标、文字与场景高光。未找到就等待；找到后记录目标、状态 `Locking Target`，在冷却已到且仍在前台时调用 `self.click(key=Lock Button, down_time=0.03)` 按一次锁定键（默认中键）并返回 `True`（表示执行了锁定动作）。按下锁定键后不会提前长按左键；确认锁定前圆点若持续可见，冷却期内不连点。下一帧起一旦识别到已锁定准星，才进入 `Attacking`。
4. 失焦、暂停、关闭或销毁任务时立即幂等 `mouse_up(key="left")` 释放攻击（不等待宽限）；`on_create` 向 `src/combat_input.py` 的 `CombatInputCoordinator` 注册为当前长按攻击者，`on_destroy` 解除注册。
5. 自动化解/自动闪避通过同一协调器的 `prompt_response()` 串行衔接：锁定时正在长按左键的话，识别到提示先松开，执行右键化解或 Shift 闪避，动作结束（包括抛异常）后由 `resume_attack_after_prompt()` 再次检查前台、提示状态、当前帧及战斗 HUD；只有 HUD 可见才立即重新按住左键并把 `_last_reticle_at` 重置为当前时刻，开启新的失锁宽限，避免动作后准星短时隐藏导致只点一下便停住。无帧或 HUD 不可见时释放并返回 `False`，不会盲目续按；提示动作期间自动战斗自己的 `run()` 不会把左键提前按回。没有长按攻击时不额外发左键。

### 测试

`tests/TestBattleVision.py` 同时保留旧 16:10 实机帧测试，并用 `ok_templates/7..14.png` 的 16:9 真截图覆盖全部新形态：第 11、12 帧命中孤立白条准星，第 7、10 帧命中怪身小圆点，8、9、10、11、12 帧的化解/闪避图标各自分类，13、14 帧与主界面不产生锁定或技能提示；测试将真实 2304×1296 帧及缩到 1280×720 的帧送入实际 `FeatureSet`，并检查返回框、置信度与子类。新增 `find_combat_hud` 测试覆盖六张 16:9 真实战斗帧、两张探索/剧情负例、720p 下采样、五张旧 16:10 正例及 1280×800 缩放；三张行走录制误触发负例在旧亮白形状检测下曾得到约 0.72–0.77 分，现须被灰度高通确认拒绝且 HUD 门控返回 `None`。`tests/TestMain.py` 覆盖注册/默认配置（`Auto Lock=False`、`Lock Loss Grace (s)=1.5`）/校验：关闭时即使有待锁定圆点且没有手动锁定也不按键、不攻击并等待锁定；已手动锁定才长按；开启时先按一次中键且冷却内不连点，确认锁定前不按左键，确认后才长按；锁定准星短暂漏检时在宽限内保持长按且不重复按下、准星重新出现刷新宽限、超过宽限或无帧、失焦/暂停/销毁才释放左键；另覆盖 HUD 不可见时即使准星命中也不长按、不按锁定键并立即释放旧长按，HUD 消失优先于失锁宽限，以及提示动作后的续按必须重新确认 HUD；化解/闪避后重新按住会开启新的宽限，并覆盖完整事件顺序和异常恢复。验证基于真实截帧与 mock 输入，仍需实机战斗观察；模板位于 `assets/battle/`，可按实际界面更新。

## 声音预警（AudioWarningTask，触发任务）

`src/tasks/AudioWarningTask.py` 是「辅助战斗」分支里的影子模式监听任务，**默认关闭**，只写日志与状态，不发送任何键鼠。在界面里打开开关后才开始监听。

| 配置项 | 默认值 | 说明 |
| --- | --- | --- |
| `_enabled` | `False` | 是否开启监听（辅助战斗分支里的独立开关） |
| `Match Threshold` | `0.8` | 最低音频匹配分（0-1） |
| `Cooldown (s)` | `0.6` | 两次记录预警之间的最小音频流时间间隔（秒），0-10 |
| `Process Name` | `SilverPalaceClient-Win64-Shipping.exe` | 只采集该游戏进程及子进程的音频 |

实现原理：

1. `src/audio_capture/` 从 ok-nte（GPL-3.0）适配 WGC 之外的另一条通道：Windows WASAPI 进程回环，通过 `ProcessLoopbackSource(process_name, include_process_tree=True)` 在后台线程按 48 kHz 读取目标进程音频，其他应用的声音不会混入。
2. `src/audio_warning.py` 对音频做 4 阶 1 kHz 零相位高通、去均值与单位归一化，再与 `assets/audio/yellow_warning_templates.npz` 里的 25 段 0.2 秒黄色攻击预警模板做 FFT 归一化互相关。每 25 ms 评估一次最近 0.225 秒缓冲区，并在缓冲区内搜索最佳偏移，因此不需要按键或画面，也不受模板相位网格影响。
3. 命中阈值且距上次命中超过冷却后，将 `WarningEvent` 放入队列；任务 `run()` 每 0.1 秒取出，在游戏窗口前台时写 `Last Warning`、`Detections` 与日志，返回 `True`。监听线程异常退出时记录错误，5 秒后再尝试重启。
4. 模板由 `tools/build_audio_warning_templates.py` 从四段录制里确认的 25 个预警点离线生成；录制文件中出现的其他音频不参与模板。

验证边界：离线回放四段录制时，阈值 0.45-0.80 下 25 个模板事件全部命中，两段红字成功躲避片段的非预警窗口最高分 0.271，未出现误报。该结果来自用于制作模板的同一批录制，属于样本内验证；真机实时监听与更多未知招式仍是影子模式观察阶段。

测试见 `tests/TestAudioWarningTask.py`：移位容错匹配与静音拒绝、冷却按音频流时间计算、注册为默认关闭的触发任务、配置校验、命中只写状态/日志不调用键鼠、失焦不记录、监听线程退出后的退避重启和关闭开关时释放监听线程。

## 新增任务

1. 在 `src/tasks/` 新建模块并继承 `src.tasks.MyBaseTask.MyBaseTask`（该基类已处理日志器与基础初始化）。
2. 在 `__init__` 中设置 `self.name`、`self.description`、`self.default_config`、`self.config_description`，必要时自定义 `validate_config` 与 `config_type`。常驻任务继承 `src.tasks.GameTriggerTask.GameTriggerTask`（`ok.TriggerTask` 的子类），并设置 `trigger_interval`、默认配置 `_enabled`。该基类保留触发任务的轮询与启停行为，但开关启用时不会调用前台输入接口，因此不会把游戏窗口拉到前台。需要归到触发任务列表的同一分支时，设置相同的 `self.trigger_branch`（如 `"Combat Assist"`，中文为「辅助战斗」）。
3. 在 `run()` 中实现逻辑；常用 API：`self.ocr()`、`self.find_one()`、`self.find_feature()`、`self.info_set()`、`self.log_info(..., notify=True)`、`self.sleep()`、`self.click()`。
4. 在 `src/config.py` 的 `onetime_tasks`（一次性任务）或 `trigger_tasks`（触发任务）中注册。
5. 在 `tests/` 中补充测试并同步翻译。多个任务测试共用一个 `TaskTestCase` 类，避免重复 `init_ok` 导致 `capture_method` 为空。

## 翻译（i18n）

- 翻译源文件位于 `i18n/zh_CN/LC_MESSAGES/ok.po` 与 `i18n/en_US/LC_MESSAGES/ok.po`，编译后的 `.mo` 由 gettext 在运行时加载。
- 新增任务名称、描述、配置项说明后，把对应 msgid/msgstr 追加进两份 `.po`。
- 重新编译 `.mo`（需要开发期安装 `polib`）：

```powershell
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ polib
.\.venv\Scripts\python.exe -c "from ok.core.translation import convert_to_mo_files; convert_to_mo_files()"
```

- 英文 `.po` 中带空格的 msgid 会自动额外生成去空格别名条目。

## 注意

- 默认配置为 `capture_method=['WGC', ...]`、`interaction=['Pynput', 'PyDirect']`。WGC 已在真实游戏上验证可用；WGC 不可用时框架会回退 BitBlt，游戏被遮挡时 BitBlt 回退可能拿到旧帧；此游戏不接受 `PostMessage` 窗口消息点击（只生效悬停态），点击任务使用 `Pynput`/`PyDirect` 前台真实输入，操作期间游戏需在前台并占用真实鼠标；调用进程完整性不能低于游戏，详见[应用配置](configuration.md)。任务里不要凭猜测写进程名或素材，已确认的游戏信息见 `src/config.py`。
