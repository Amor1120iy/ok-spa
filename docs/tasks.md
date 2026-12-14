# 任务开发

当前仓库只有一个业务任务：`src/tasks/ScreenReadTask.py` 中的 `ScreenReadTask`（画面文字扫描）。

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

`tests/TestMain.py` 中 `TestScreenReadTask` 基于框架的 `TaskTestCase`：

- 默认配置检查；
- 区域参数合法值、越界/类型错误、倒置与空区域的校验；
- 载入 `tests/images/main.png` 并对右下区域做真实 OCR，断言识别数量与「商城」。

测试将 `Save Screenshot` 设为 `False`，避免异步文件副作用。运行方式见[快速开始](getting-started.md)。

## 新增任务

1. 在 `src/tasks/` 新建模块并继承 `src.tasks.MyBaseTask.MyBaseTask`（该基类已处理日志器与基础初始化）。
2. 在 `__init__` 中设置 `self.name`、`self.description`、`self.default_config`、`self.config_description`，必要时自定义 `validate_config` 与 `config_type`。
3. 在 `run()` 中实现逻辑；常用 API：`self.ocr()`、`self.find_one()`、`self.find_feature()`、`self.info_set()`、`self.log_info(..., notify=True)`、`self.sleep()`、`self.click()`。
4. 在 `src/config.py` 的 `onetime_tasks`（或 `trigger_tasks`）中注册。
5. 在 `tests/` 中补充测试并同步翻译。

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

- 当前 `require_bg=True` 与输入/截图默认顺序来自模板，尚未在《白银之城》上验证；若游戏不兼容后台截图或后台点击，需要根据真机测试结果调整。
- 所有尚未确认的游戏信息都在 `src/config.py` 中以注释或说明标注，不要凭猜测填写进程名或素材。
