# 开发与发布

本页面向希望运行源码、修改任务、调整模板或发布版本的贡献者。只想使用 ok-spa 请从[快速开始](getting-started.md)开始。

项目使用 Python 3.12、ok-script 3（`ok-script==3.0.23`）和 PySide6 桌面界面，以 AGPL-3.0-or-later 许可开源。

## 项目结构

| 路径 | 内容 |
| --- | --- |
| `src/config.py` | 应用默认设置、任务注册和触发分支 |
| `src/tasks/` | 一次性任务与常驻触发任务 |
| `src/` | 视觉识别、输入、地产流程、模板分组、更新和诊断等模块 |
| `assets/` | 战斗、咖啡工坊、红藤卡牌和通用模板资源 |
| `tests/` | 离线单元测试、任务测试及 `images/`、`fixtures/` 样本 |
| `tools/` | 检查脚本和 MCP 调试客户端 |
| `i18n/` | `zh_CN` 与 `en_US` 的 gettext 文案 |
| `docs/` | 中英文文档源文件，由 MkDocs 构建 |
| `.github/workflows/` | 测试、打包、发布和可选上传流程 |

## 本地运行

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt --no-deps
.\.venv\Scripts\python.exe main_debug.py
```

`.venv/`、`logs/`、`configs/`、`screenshots/`、`cache/`、`site/` 和构建产物是本机运行产物，不应提交到版本库。

## 任务与设置

- 手动执行的一次性任务继承 `BaseTask`，按玩法放在 `src/tasks/`，并注册到 `src/config.py` 的 `onetime_tasks`。周期检查的常驻任务继承 `TriggerTask`，注册到 `trigger_tasks`；辅助战斗使用独立的 `trigger_branch`。
- 任务设置的默认值写在任务类的 `default_config` 中，配置项说明写在 `config_description` 中。任务名称、提示和选项文案通过 gettext 提供。
- 新增任务、修改任务注册或配置结构后，需要重启应用才能在界面中看到。只修改任务 Python 逻辑时，可以在开发过程中重新加载对应模块。
- 用户文档只描述可观察的行为和用户可调整的设置。模板名称、特征点坐标、测试辅助函数名和某次排查的具体过程应留在源码注释或开发记录中；如果技术细节会影响使用，请改写成用户能观察到的现象和操作方法。

## 模板与画面资源 {#templates-and-visual-assets}

`assets/battle/` 保存简化战斗、化解和闪避相关模板，`assets/coffee/`、`assets/cardgame/` 保存对应玩法资源，`assets/templates/` 保存登录、跳过剧情和线索等通用模板。

- 开发、截图、标定和测试以真实 **16:9** 画面为主，首选 2304×1296 采集，同时兼容 1920×1080 等常见分辨率和最低 1280×720 的客户端区域。不要把 16:10 截图拉伸后当作 16:9 样本。
- 16:10 模板仅作历史兼容。旧的 16:10 模板在重新拍摄并标定前，按尚未适配 16:9 处理。
- 模板页的分组用于整理同一界面的不同外观样本或不同用途的截图，例如同一线索图标的多个变体。分组保存在 `ok_templates/template_groups.json`，不会修改原始模板图片或 COCO 标注，也不代表任意新截图都能被识别。
- 修改识别规则后，应分别验证正面样本、外观变体、遮挡、失焦和不匹配画面，确认不会在普通界面上误触发。

## 检查与测试

```powershell
.\.venv\Scripts\python.exe run_tests.py
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

`tools/check.py` 会一起执行上述检查。测试必须可以离线运行：

- 使用 `TaskTestCase` 和 `tests/images/` 中的真实截图，用 mock 或假实现替代输入、帧源、OCR 和等待。
- 不要在单元测试中向真实游戏发送键鼠输入，也不要依赖正在运行的游戏。
- 涉及领取、资源消耗和恢复的逻辑，至少覆盖成功、超时、读数不一致、前台丢失和重复运行五种情况。
- 视觉和输入判断应验证画面条件、冷却、释放按键和恢复执行，不要把帧率或固定耗时写进测试假设。

## 使用 MCP 调试

源码运行默认启用内置 MCP 服务，发布包默认关闭。它只监听 `127.0.0.1`，每次启动的端口和一次性 bearer token 会写入 `logs/mcp/connections/<pid>-<port>.json`，端口可在主配置中修改。MCP 能读取画面、执行代码和发送输入，请勿把 token 或连接文件交给不可信的人。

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

- Windows PowerShell 5.1 可能吞掉内联 JSON 的双引号。带参数的工具调用请从标准输入传入 JSON，或写入 UTF-8 文件后使用 `@args.json`；`screenshot` 等无参数调用可以省略参数。
- `run_code` 的 `source` 是模块级代码，不能在顶层写 `return`，最后一个表达式就是返回值。`self` 是新的任务实例，修改 `self.config` 只影响本次调用；`ocr()` 等异步方法需要 `await`。
- `reload_tasks` 接收 `tasks` 输出的完整 ID（`模块.类`），不是短类名。新增任务注册或配置结构变化仍需重启应用。
- `run_task` 或 `run_code` 执行期间，一次性任务会停止，触发任务会暂停，结束后恢复。一次只能运行一个 run。`stop_task` 结束当前运行；`exit_process` 会退出整个应用并关闭界面，请谨慎使用。
- 查看原始画面使用 `screenshot`，查看完整日志请读取 `get_run_status` 返回的 `log_path` 指向的 `run.log`。MCP 运行期间不要用桌面自动化同时操作同一个窗口。
- 真机 WGC 抓屏和 Pynput/PyDirect 输入需要在普通用户的交互桌面会话中运行。受限沙箱、低权限子进程或无桌面的 CI 不能用于真机键鼠验证。
- 调试和验证优先使用内置 MCP，不要另外编写直接启动 `init_ok` 的探测脚本。

## 多语言与文档

修改任务名称、设置说明或用户可见文案时，同步更新 `i18n/zh_CN/LC_MESSAGES/ok.po` 和 `i18n/en_US/LC_MESSAGES/ok.po`，再重新生成对应的 `ok.mo`。可以使用以下命令检查遗漏：

```powershell
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
```

文档变更需要同步更新 `README.md`、`README_en.md`、`docs/*.md` 和 `docs/en/*.md`；调整导航时检查 `docs/mkdocs.yml`。写完后运行严格构建，确保没有失效链接、缺失锚点或只更新一种语言：

```powershell
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

## 打包、更新与发布

- `pyappify.yml` 定义 Windows 独立包、随包 Python、图标和 GitHub Releases 更新源。`pyappify` 是运行时组件，本地没有独立打包 CLI，不支持 `python -m pyappify`。
- 推送 `v*` 标签后，`.github/workflows/build.yml` 会运行测试，并通过 `ok-oldking/pyappify-action@master` 打包。工作流会发布全量压缩包、安装程序和更新描述等资产，客户端据此自动更新。源码运行不会自动更新。
- 发布前应确认真实版本变更和可下载的 Release 资产，不要伪造版本号或随意创建标签。
- 从 GitHub 下载较慢时，用户可在关于页配置 GitHub Mirror；检查版本列表仍会访问 `api.github.com`。对应设置保存在 `configs/update_mirror.json`，也可用环境变量 `OK_SPA_UPDATE_MIRROR` 指定。
- MirrorChyan 发布为可选功能，需要申请资源 ID 并配置 `vars.MIRRORCHYAN_RID` 与 `secrets.MirrorChyanUploadToken`。目前尚未开通，未配置时相关上传工作流会自动跳过。
- GitHub 推送受限时，可使用 `gh api` 或等价的认证方式。不要为此改写提交历史或泄露凭据。

## 提交前检查

确认 `git status` 只包含预期的源码、测试、文案和文档修改，不提交运行产物或个人配置。运行 `tools/check.py` 或上面的三项独立检查，并确认中文和英文用户文档内容一致。许可证全文见 [`LICENSE`](https://github.com/yiboTvT/ok-spa/blob/main/LICENSE)，第三方来源和原始许可见 [`third_party/`](https://github.com/yiboTvT/ok-spa/tree/main/third_party)。
