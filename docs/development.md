# 开发与发布

本页面向希望运行源码、修改任务、换用新模板或发布版本的贡献者。普通用户只需要阅读[快速开始](getting-started.md)。

项目使用 Python 3.12、ok-script 3（`ok-script==3.0.23`）和 PySide6 桌面界面，许可证为 AGPL-3.0-or-later。

## 项目结构

| 路径 | 内容 |
| --- | --- |
| `src/config.py` | 应用配置默认值、任务注册与触发分支 |
| `src/tasks/` | 一次性任务与触发任务 |
| `src/` | 视觉识别、输入、地产流程、模板分组、更新与诊断等模块 |
| `assets/` | 战斗、咖啡、卡牌和通用模板资源 |
| `tests/` | 离线单元/任务测试及 `images/`、`fixtures/` 样本 |
| `tools/` | 检查脚本和 MCP 调试客户端 |
| `i18n/` | `zh_CN`、`en_US` 的 gettext 文案 |
| `docs/` | 中英文文档源文件，由 MkDocs Material 构建 |
| `.github/workflows/` | 测试、打包、发布和可选上传流程 |

## 本地运行

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt --no-deps
.\.venv\Scripts\python.exe main_debug.py
```

`.venv/`、`logs/`、`configs/`、`screenshots/`、`cache/` 和构建产物都不应提交。

## 任务与设置

- 需要在任务列表手动执行的任务实现 `BaseTask`，在 `src/tasks/` 中按玩法命名，并注册到 `src/config.py` 的 `onetime_tasks`；周期检查的触发任务实现 `TriggerTask`，注册到 `trigger_tasks`。
- 触发任务中的辅助战斗使用独立触发分支。展示到界面上的开关由任务配置持久化，默认值写在任务类的 `default_config`；面向用户的说明和选项名称通过 gettext 提供。
- 新增任务、修改任务注册或配置结构后，需要重启应用才能在界面看到；仅修改任务 Python 逻辑时，可在开发运行中重新加载对应模块。
- 现有任务页面只描述行为和用户可调设置。不要把手牌模板名、特征点坐标、某次对话里的排查结论或内部测试函数写进用户文档；它们若影响使用，应以用户能观察到的行为表达，否则留在源码注释或开发记录中。

## 模板与画面资源 {#templates-and-visual-assets}

`assets/battle/` 保存简化战斗、化解和闪避相关模板，`assets/coffee/`、`assets/cardgame/` 保存对应玩法资源，`assets/templates/` 保存登录、跳过剧情和线索等通用模板。

- 以真实 **16:9** 截图开发、标定和测试，推荐使用 2304×1296 采集样本，同时兼容 1920×1080 和不低于 1280×720 的常见 16:9 客户区。不要通过拉伸 16:10 截图冒充 16:9 样本。
- 16:10 模板仅作历史兼容；未重新实拍和标定的旧模板按未适配 16:9 处理。
- 模板页的「分组」用于整理多个外观样本或不同用途的截图，例如同一线索图标的多个变体。分组保存在 `ok_templates/template_groups.json`，不改变 COCO 标注或图片，也不代表任意新截图都能识别。
- 调整识别规则后，分别验证正面样本、变体、遮挡、失焦和不匹配画面，确认不会在普通界面上误触发。

## 检查与测试

```powershell
.\.venv\Scripts\python.exe run_tests.py
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

`tools/check.py` 会把上述检查一起执行。测试必须可离线运行：

- 使用 `TaskTestCase` 和 `tests/images/` 中的真实截图；输入、帧源、OCR 和时间等待用 mock 或假实现替换。
- 不要在 unittest 中向真实游戏发送键鼠输入，也不要依赖正在运行的游戏。
- 涉及领取、资源消耗和失败恢复的逻辑，至少覆盖成功、超时、读数不一致、前台丢失和重复运行五种情况。
- 战斗视觉与输入判断优先验证画面条件、冷却、松开和恢复，不要把帧率或固定耗时写进测试假设。

## MCP 开发调试

源码运行默认启用项目内置 MCP 供本地调试，发布包默认关闭。它只监听 `127.0.0.1`，每次启动的端口和一次性 bearer token 记录在 `logs/mcp/connections/<pid>-<port>.json`；端口可在主配置中修改。MCP 能读取画面、执行代码和发送输入，不要把 token 或连接文件公开发给不可信的人。

仓库提供了封装客户端：

```powershell
.\.venv\Scripts\python.exe tools\mcp_call.py servers
.\.venv\Scripts\python.exe tools\mcp_call.py tools
.\.venv\Scripts\python.exe tools\mcp_call.py tasks
.\.venv\Scripts\python.exe tools\mcp_call.py call screenshot
'{"source": "(self.width, self.height)"}' | .\.venv\Scripts\python.exe tools\mcp_call.py call run_code -
'{"task_ids": ["src.tasks.AutoEstateTask.AutoEstateTask"]}' | .\.venv\Scripts\python.exe tools\mcp_call.py call reload_tasks -
.\.venv\Scripts\python.exe tools\mcp_call.py wait <run_id>
```

使用要点：

- Windows PowerShell 5.1 可能吞掉内联 JSON 的引号。带参数的工具请从标准输入传入，或写进 UTF-8 文件后用 `@args.json`；只有 `screenshot` 这类无参数调用可以省略参数。
- `run_code` 的 `source` 是模块级代码，不能在最外层写 `return`，最后一个表达式就是返回值。`self` 是新的任务实例；修改 `self.config` 只影响本次调用。`ocr()` 等异步方法需要 `await`。
- `reload_tasks` 接收 `tasks` 返回的完整 ID（`模块.类`），不是短类名。新增任务注册或配置结构变化仍需重启应用。
- `run_task`、`run_code` 期间，一次性任务会暂停、触发任务会暂停，结束后恢复；一次只能跑一个 run。用 `stop_task` 结束本次运行，`exit_process` 会退出整个应用并关闭界面，应谨慎使用。
- 需要原始画面用 `screenshot`，需要完整日志则读取 `get_run_status` 返回的 `log_path` 指向的 `run.log`。不要在 MCP 运行期间通过桌面自动化同时操作同一个窗口。
- 真机 WGC 抓屏和 Pynput/PyDirect 输入应在普通用户的交互桌面会话中运行。受限沙箱、低权限子进程或没有桌面的 CI 不能用于真机取键鼠验证。
- 优先使用 MCP 做探测与验证，不要再另建直接启动 `init_ok` 的探测脚本。

## 多语言与文档

修改任务名称、配置项说明或面向用户的提示文案时，同步更新 `i18n/zh_CN/LC_MESSAGES/ok.po` 与 `i18n/en_US/LC_MESSAGES/ok.po`，再生成对应 `ok.mo`。可用项目检查脚本核对遗漏：

```powershell
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
```

文档改动要同步更新 `README.md`、`README_en.md`、`docs/*.md` 和 `docs/en/*.md`，涉及导航时检查 `docs/mkdocs.yml`。写完后必须通过严格构建，避免失效链接、未定义锚点和只更新一种语言的页面。

```powershell
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

## 打包、更新与发布

- `pyappify.yml` 定义 Windows 独立包、随包 Python、图标与 GitHub Releases 更新源；`pyappify` 是运行时组件，本地没有独立打包 CLI，不要假设 `python -m pyappify` 可用。
- 推送 `v*` 标签后，`.github/workflows/build.yml` 会运行测试并通过 `ok-oldking/pyappify-action@master` 打包，发布全量压缩包、安装程序和更新描述等资产，客户端据此自动更新。源码运行不会自动更新。
- 不要伪造版本号或随意创建发布标签。正式发布需要真实版本变更和可下载的 Release 资产。
- GitHub 下载较慢时，用户可在关于页配置 GitHub Mirror；检查版本列表仍访问 `api.github.com`。相关环境变量为 `OK_SPA_UPDATE_MIRROR`，持久化在 `configs/update_mirror.json`。
- MirrorChyan 发布为可选项，需要申请资源 ID 并配置 `vars.MIRRORCHYAN_RID` 与 `secrets.MirrorChyanUploadToken`；目前尚未开通，未配置时相关上传工作流会自动跳过。
- 远端 GitHub 推送受限时可使用 `gh api` 或等价认证方式，不要为此改写提交历史或泄露凭据。

## 提交前检查

确认 `git status` 只包含预期的源码、测试、文案与文档，不提交运行产物或个人配置。然后运行 `tools/check.py` 或上面三项独立检查，并核对本次变更的用户文档与英文翻译一致。许可证全文见仓库根目录 `LICENSE`，第三方来源与原始许可见 `third_party/`。
