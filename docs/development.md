# 开发与发布

## 开发期 MCP

ok-spa 使用 ok-script 3 内置的 MCP（Model Context Protocol）服务作为开发期调试接口。它由一个本地 HTTP 端点（默认 `http://127.0.0.1:8765/mcp`）组成，只绑定回环地址，每次启动生成随机 bearer token，连接信息写在 `logs/mcp/connections/<pid>-<port>.json`。

- 默认配置：`src/config.py` 的 `mcp.enabled = True`，`port = 8765`，`artifact_directory = 'logs/mcp'`，`retention_days = 7`。关闭时把 `enabled` 改为 `False` 后重启。
- 运行日志/skill/观测图片、代码运行产物都落在 `logs/mcp/`（已 git 忽略）；run 的日志路径由 `get_run_status` 返回。
- 普通用户玩游戏不需要也不关心 MCP；MCP 只是让编码代理在**正在运行的应用**上做截图、OCR/数值探测、任务热重载与试跑，避免另起一套窗口和抓屏上下文。

### 在应用内启用

推荐用桌面快捷方式 `ok-spa.lnk`（正常用户完整性）启动 GUI，应用会按配置自动监听。也可以在 GUI「设置 → 基本选项」中打开 **Enable MCP Server**（框架默认关闭，本项目配置文件默认打开）。

手工调试时也可以不经 GUI 启动控制台 MCP：

```powershell
.\.venv\Scripts\python.exe -m ok mcp --config src.config:config
```

同一个项目同一时间只运行一个 runtime；如果 GUI 已在运行，先退出 GUI 再用命令行启动。不要在开发期用 CUA 或另一份进程去操作正在被 MCP 使用的运行中窗口。

### 团队/代理约定

仓库根目录 [`AGENTS.md`](https://github.com/yiboTvT/ok-spa/blob/main/AGENTS.md) 要求所有 AI 编码代理从 2026-12-15 起开发期必须走 MCP（截图、OCR、状态探测、任务试跑与状态查询），不要另起 `init_ok` 探测脚本或 CUA 点任务。没有游戏或 CI 环境时，保底验证用 `TaskTestCase` + `tests/images/` 真图测试，并对输入/帧源做 mock，不把向真实游戏发送键鼠的测试放进 unittest。

### 本仓库的 MCP 客户端

`tools/mcp_call.py` 是零额外依赖（只用已安装的 `mcp` SDK）的小客户端：

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py tools\mcp_call.py servers                 # 查看当前连接
& $py tools\mcp_call.py tools                   # 列出工具与说明
& $py tools\mcp_call.py skills develop          # 读取 ok-script 开发 skill
& $py tools\mcp_call.py tasks                   # 列出注册任务与完整 task_id
& $py tools\mcp_call.py call screenshot           # 保存当前游戏帧，返回绝对路径/尺寸
'{"source": "(self.width, self.height)"}' | & $py tools\mcp_call.py call run_code -
& $py tools\mcp_call.py wait <run_id>            # 轮询 get_run_status 到终态
'{"task_ids": ["src.tasks.AutoEstateTask.AutoEstateTask"]}' | & $py tools\mcp_call.py call reload_tasks -
```

- 参数传递：无参数工具可省略 JSON 或写 `{}`；带参数工具把 JSON 通过管道传给 `-`（stdin），或存成 UTF-8 文件后传 `@args.json`。Windows PowerShell 5.1 直接传内联 JSON 给原生 exe 会丢失双引号，客户端会给出明确报错提示。
- `run_code` 的 `source` 在模块级执行：**不要写顶层 `return`**，把返回值写成最后一条表达式。`self` 绑定一个新的 `BaseTask` 实例，可 `await self.ocr(...)`、`self.next_frame()`、读取 `self.width/height` 等；直接改 `self.config` 只影响本次 run。
- `task_ids` 用 `tasks` 输出里的完整 ID（`src.tasks.XxxTask.XxxTask`），不是短类名；改了任务 Python 代码后先 `reload_tasks`，再 `run_code`/`run_task` 验证。新注册任务或默认配置结构变化需要重启 App。
- `run_task` 需要 `file_path`（临时任务文件），适合需要完整 reset→verify→run 流程的验证；`run_code` 更快，适合探测。每次只允许一个 run；`stop_task(run_id)` 停 run；`exit_process(reason=...)` 会关闭整个 App。
- MCP 执行期间一次性任务会停止、触发任务会暂停，结束后恢复——不要在用户正在的战斗中随意发真实键鼠的 `run_code`；探测优先只读。
- 细节以安装的 `ok-script` 文档为准：`.venv/Lib/site-packages/ok/agent_resources/docs/mcp.md`。

### 无 MCP 时的验证

- `tests/TestMain.py` 用 `TaskTestCase` 加载真实截图（`tests/images/main.png`、`resolve_prompt.png`、`dodge_prompt.png`），真实跑 onnxocr/触发任务逻辑，并 mock 输入，确保单测不发真实键鼠。
- 本机 `.venv` 子进程在 DSH 工作区中可能是 Low 完整性，不能用于真机 WGC/前台输入验证；用桌面快捷方式或正常权限运行时验证。
- 相关真实抓帧证据和手动验证脚本曾放在 `cache/`（已忽略，不提交）。

## 一键检查

```powershell
.\.venv\Scripts\python.exe tools\check.py
```

依次执行：`run_tests.py`（单元测试）→ `.agents/skills/ok-script-i18n/scripts/task_i18n_helper.py check --i18n i18n`（i18n 只读检查）→ `python -m mkdocs build --strict`（文档严格构建）。任一步失败返回非零；用 `--skip-docs` / `--skip-i18n` 可缩短本地循环。

修改任务/配置文案后，从 `.po` 重新编译 `.mo` 并运行 i18n 检查：

```powershell
.\.venv\Scripts\python.exe -c "import polib; [polib.pofile(p).save_as_mofile(p[:-3]+'.mo') for p in ['i18n/zh_CN/LC_MESSAGES/ok.po','i18n/en_US/LC_MESSAGES/ok.po']]"
.\.venv\Scripts\python.exe .agents\skills\ok-script-i18n\scripts\task_i18n_helper.py check --i18n i18n
```

## 打包与发布

发布产物是 pyappify 的 Windows 独立包（内含解释器与依赖），源码运行不会自动更新。

- `pyappify.yml`：`uac: true`（游戏需正常权限才有 WGC/真实输入）、图标 `icons/icon.png`、主脚本 `main.py`、依赖 `requirements.txt` 以 `--no-deps` 安装、`use_pythonw: true`、`show_add_defender: true`；当前 profile 为 Global，更新源仅 GitHub Releases `yiboTvT/ok-spa`。不设置 `git_url`（pyappify-action 会自动打包本地检出文件，而不是克隆更新仓库）。
- `.github/workflows/build.yml`：仅在推送 `v*` tag 时触发：检出 → Python 3.12 → 安装 `--no-deps` 锁定依赖 → 跑 `run_tests.py` → 设 `APP_VERSION`（tag 去掉前缀 `v`）→ `ok-oldking/pyappify-action@master`（`add_version_name: true`、`package_update: true`）→ 用 `softprops/action-gh-release@v2` 上传 `pyappify_dist/*` 到 GitHub Releases。
- 发布步骤：先确保 main 分支测试通过并提交全部改动，然后 `git tag v0.2.0` 并推送 tag；也可在 GitHub 仓库用 Release/Tag 发布，工作流负责构建。版本号来自 tag，不需要手改 `src/config.py` 的 `dev`。
- 本地无法直接打包：`pyappify` 依赖包是运行时组件（`pyappify.exe` 只是占位入口，没有 `python -m pyappify` CLI），真正的构建由 CI 里的 `ok-oldking/pyappify-action@master` 完成。本地只能校验 YAML 语法（`python -c "import yaml; yaml.safe_load(open('pyappify.yml', encoding='utf-8'))"`），产物与更新索引以 tag 触发的工作流为准。

## 应用更新镜像站

`src/update_mirror.py` 在启动时（`main.py` 调用 `install_update_mirror()` 与 `install_update_mirror_ui()`）改写 pyappify 1.0.28 的下载入口：`package_update._open` 统一负责版本索引 JSON 与增量/全量包下载，`package_range.RemoteFile._open` 负责分段读取全量包，两者都会把 `github.com` / `raw.githubusercontent.com` / `gist.githubusercontent.com` 的 HTTPS 地址改成镜像地址。镜像输入框由 `install_update_mirror_ui()` 包装 `ok.ui.qt.about.UpdateCard.UpdateCard.__init__` 插入 App update 卡片（版本控件与更新日志之间），不是设置页条目；输入值单独存在 `configs/update_mirror.json`（`Config('update_mirror', {'mirror': ''})`），默认空 = 直连，输入停止 400ms 或失焦/回车即保存；环境变量 `OK_SPA_UPDATE_MIRROR` 优先（`direct`/`off` 表示关闭）。`api.github.com` 与 MirrorChyan 链接不改写。升级 `pyappify` 后若上述内部函数改名或签名变化，需要同步调整包装层并重跑 `tests/TestUpdateMirror.py`。

## Mirror酱（可选，当前未开通）

Mirror酱需要先在 [MirrorChyan](https://mirrorchyan.com/) 注册项目，获得 resource ID（RID）与上传 token。本项目尚未开通，因此：

1. `pyappify.yml` 的 `update.sources` 不包含 mirrorchyan 源（否则更新检查会查不到资源）。
2. `.github/workflows/mirrorchyan.yml` 的上传 job 带 `if: ${{ vars.MIRRORCHYAN_RID != '' }}`（GitHub 不允许在 job `if` 中直接引用 secrets），未配置 RID 时自动跳过；配置后在 `v*` tag 推送或手动 `workflow_dispatch` 时上传。工作流用 `vars.MIRRORCHYAN_RID` 作为 rid、`secrets.MirrorChyanUploadToken` 作为上传 token（RID 已填但 token 缺失时上传步骤会报错）；`vars.MIRRORCHYAN_OS` / `vars.MIRRORCHYAN_ARCH` 可选，缺省为 `win` / `x64`，按 MirrorChyan 后台要求填写。`.github/workflows/mirrorchyan_release_note.yml` 在 Release 编辑/发布或手动触发时同步更新说明，同样依赖 RID 配置。
3. 接入步骤：注册项目 → 在 GitHub 仓库 Settings → Secrets and variables → Actions 配置 `vars.MIRRORCHYAN_RID`、`secrets.MirrorChyanUploadToken` → 在 `pyappify.yml` 的 `update.sources` 顶部加 `- type: mirrorchyan` / `rid: <RID>` → 在 `src/config.py` 取消注释对应 `mirrorchyan_rid` → 下次 tag 发布自动上传。

## 变更检查清单

- 单测/文档/i18n：`tools/check.py` 全绿。
- 改了任务或触发逻辑：用 MCP `reload_tasks` + `run_code`（或 `run_task`）在真实应用里只读探测/验证，再在游戏里人工确认。
- 不要提交 `.venv/`、`cache/`、`logs/`、`screenshots/`、`site/`、`configs/`、`pyappify_dist/` 等运行产物。
- 发版前确认 `AGENTS.md`、中英文 README 与 docs 与配置一致。
