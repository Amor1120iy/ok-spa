# 任务开发

当前仓库有三个业务任务：一次性任务 `ScreenReadTask`（画面文字扫描）与两个触发任务 `AutoResolveTask`（自动化解）、`AutoDodgeTask`（自动闪避）。两个战斗触发任务通过 `group_name = "Combat Assist"` 归入任务页的「辅助战斗」分组标签，分组内每个任务各自一行、各自带启用开关。

## 画面文字扫描（ScreenReadTask）

### 配置项

| 配置键 | 默认值 | 说明 |
| --- | --- | --- |
| `Left` | `0.0` | 识别区域左上角的相对 X 坐标（0-1） |
| `Top` | `0.0` | 识别区域左上角的相对 Y 坐标（0-1） |
| `Right` | `1.0` | 识别区域右下角的相对 X 坐标（0-1） |
| `Bottom` | `1.0` | 识别区域右下角的相对 Y 坐标（0-1） |
| `Save Screenshot` | `True` | 是否保存带识别框的截图到 `screenshots/` |

坐标均为相对于当前帧宽高的比例，与窗口分辨率无关。校验规则：

- 四个值必须是 `0` 到 `1` 之间的数字（拒绝布尔值与字符串）。
- `Left < Right` 且 `Top < Bottom`，否则视为空区域/倒置区域并拒绝保存。
- 校验同时覆盖界面修改与已有用户配置加载时的校验。

### 执行逻辑

1. 读取当前帧（框架自动截图，支持 WGC / BitBlt）。
2. 调用 `self.ocr(left, top, right, bottom, threshold=0.2, log=True)` 识别区域内全部文字。
3. 把结果写入任务信息，可在界面查看：
   - `Recognized Count`：识别到的文本框数量；
   - `Recognized Text`：文本框文字列表；
   - `Recognized Lines`：每行包含文字、左上角坐标、宽高与置信度。
4. 通过 `log_info(..., notify=True)` 在任务日志中输出汇总或“未识别到文字”的提示。
5. 若 `Save Screenshot` 为真，调用 `self.screenshot('screenread', show_box=True)` 异步保存 `screenshots/screenread_original.png` 与带识别框的 `screenread_boxed.png`（带时间戳避免重名）。

### 测试

`tests/TestMain.py` 中 `TestOkSpaTasks` 基于框架的 `TaskTestCase`：

- 默认配置检查；
- 区域参数合法值、越界/类型错误、倒置与空区域的校验；
- 载入 `tests/images/main.png` 并对右下区域做真实 OCR，断言识别数量与「商城」。

测试将 `Save Screenshot` 设为 `False`，避免异步文件副作用。运行方式见[快速开始](getting-started.md)。

## 自动化解（AutoResolveTask，触发任务）

`src/tasks/AutoResolveTask.py` 继承 `TriggerTask`，常驻在后台轮询当前帧；当画面中识别到敌人攻击的慢动作「化解」提示时，点击鼠标右键。

### 配置项

| 配置键 | 默认值 | 说明 |
| --- | --- | --- |
| `_enabled` | `True` | 是否启用该触发任务 |
| `Prompt Text` | `["化解", "Resolve"]` | 要匹配的提示文字列表（OCR 文本，可增删其他语言） |
| `Left` | `0.2` | OCR 检测区域左上角相对 X（0-1） |
| `Top` | `0.25` | OCR 检测区域左上角相对 Y（0-1） |
| `Right` | `0.8` | OCR 检测区域右下角相对 X（0-1） |
| `Bottom` | `0.8` | OCR 检测区域右下角相对 Y（0-1） |
| `OCR Threshold` | `0.5` | 判定为提示所需的最低 OCR 置信度（0-1） |
| `Click Cooldown (s)` | `0.8` | 两次自动右键的最小间隔（秒），0-10 |

校验规则与 `ScreenReadTask` 相同：区域为 0-1 数字且不能为空/倒置；`Prompt Text` 必须是非空字符串列表；`OCR Threshold` 在 0-1；`Click Cooldown (s)` 在 0-10（拒绝布尔值）。

### 执行逻辑

1. 框架按 `trigger_interval = 0.2` 秒调度 `run()`。
2. 若距上次点击不足 `Click Cooldown (s)`，直接返回 `False`。
3. 仅在游戏窗口处于前台时执行（`hwnd_window.is_foreground()`），否则返回 `False`。
4. 调用 `self.ocr(left, top, right, bottom, match=..., threshold=...)` 匹配提示文字；未检测到返回 `False`。
5. 命中后记录 `Last Prompt`，以命中文字框中心为坐标调用 `self.right_click(x, y)`，在任务日志提示（`notify=True`），返回 `True`。

注意：`Pynput`/`PyDirect` 是前台真实输入，触发点击时游戏必须在前台；游戏被遮挡时 WGC 仍可抓帧，但右键不会在后台生效。

### 测试

`TestOkSpaTasks` 中与 `AutoResolveTask` 相关的用例（都在同一个 `TaskTestCase` 类中共享一次 `init_ok`）：

- 注册为已启用的 `TriggerTask`，`trigger_interval > 0`，并出现在 `config['trigger_tasks']`；
- 默认配置、区域/提示词/阈值/冷却参数校验；
- 载入 `tests/images/resolve_prompt.png` 做真实 OCR，命中「化解」并调用一次右键（坐标位于 1094x866 帧内）；
- 普通画面 `tests/images/main.png` 不点击；非前台不点击；冷却时间内不重复点击。

## 自动闪避（AutoDodgeTask，触发任务）

`src/tasks/AutoDodgeTask.py` 继承 `TriggerTask`，常驻轮询当前帧；当 OCR 识别到敌人攻击的慢动作「闪避」提示（提示上方是 Shift 键图标）时，在游戏窗口处于前台的前提下自动按下 Shift 键。

### 配置项

| 配置键 | 默认值 | 说明 |
| --- | --- | --- |
| `_enabled` | `True` | 是否启用该触发任务（即「辅助战斗」分组内自动闪避的开关） |
| `Prompt Text` | `["闪避", "Dodge"]` | 要匹配的闪避提示文字列表 |
| `Dodge Key` | `"shift"` | 识别到提示时要按下的按键；单字符或框架支持的键名（如 `shift`、`space`） |
| `Key Hold (s)` | `0.05` | 按键按下的持续时间（秒），0-1 |
| `Left` | `0.2` | OCR 检测区域左上角相对 X（0-1） |
| `Top` | `0.25` | OCR 检测区域左上角相对 Y（0-1） |
| `Right` | `0.8` | OCR 检测区域右下角相对 X（0-1） |
| `Bottom` | `0.8` | OCR 检测区域右下角相对 Y（0-1） |
| `OCR Threshold` | `0.5` | 判定为提示所需的最低 OCR 置信度（0-1） |
| `Press Cooldown (s)` | `0.8` | 两次自动按键的最小间隔（秒），0-10 |

校验规则：区域为 0-1 数字且 `Left < Right`、`Top < Bottom`；`Prompt Text` 必须是非空字符串列表；`OCR Threshold` 在 0-1；`Press Cooldown (s)` 在 0-10；`Key Hold (s)` 在 0-1；`Dodge Key` 为非空字符串且必须是单字符或 ok-script 支持的命名按键（以上数值参数均拒绝布尔值）。

### 执行逻辑

1. 框架按 `trigger_interval = 0.2` 秒调度 `run()`。
2. 冷却未到直接返回 `False`；游戏窗口不在前台返回 `False`。
3. 调用 `self.ocr(left, top, right, bottom, match=..., threshold=...)` 匹配闪避提示；未检测到返回 `False`。
4. 命中后记录 `Last Prompt`，按 `Dodge Key`、`Key Hold (s)` 调用 `self.send_key(key, down_time=hold, after_sleep=0.05)`，日志提示（`notify=True`），返回 `True`。

说明：自动化解与自动闪避都是独立触发任务，默认均启用，但在「辅助战斗」分组里可以分别关闭；`Pynput`/`PyDirect` 是前台真实键盘/鼠标输入，游戏必须保持前台，操作期间会短暂占用键盘/鼠标。

### 测试

- 与自动化解同属 `Combat Assist` 分组；
- 注册为已启用的 `TriggerTask`，默认配置与全部配置项校验；
- 载入 `tests/images/dodge_prompt.png` 做真实 OCR，命中「闪避」并调用一次 `send_key("shift", down_time=0.05)`；
- 普通画面不按键；非前台不按键；冷却时间内不重复按键；`_is_foreground()` 使用框架 `hwnd` 对象。

## 新增任务

1. 在 `src/tasks/` 新建模块并继承 `src.tasks.MyBaseTask.MyBaseTask`（该基类已处理日志器与基础初始化）。
2. 在 `__init__` 中设置 `self.name`、`self.description`、`self.default_config`、`self.config_description`，必要时自定义 `validate_config` 与 `config_type`。常驻任务改为继承 `ok.TriggerTask.TriggerTask`（或 `ok.TriggerTask`），并设置 `trigger_interval`、默认配置 `_enabled`。需要归到同一个任务页分组标签时，给这些任务设置相同的 `self.group_name`（如 `"Combat Assist"`，中文翻译为「辅助战斗」）。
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
