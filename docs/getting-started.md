# 快速开始

## 1. 环境要求

- Windows 10 / 11
- Python 3.12（本文命令显式使用 `.venv\Scripts\python.exe`，不需要激活虚拟环境）
- 目标游戏为桌面窗口模式；不需要安装模拟器或 Android 工具

## 2. 安装依赖

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ --no-deps --upgrade -r requirements.txt
```

说明：

- `requirements.txt` 已锁定 ok-script 3.0.23 及全部传递依赖，安装时使用 `--no-deps` 避免重新解析。
- 若当前 pip 在收集元数据阶段长时间无进展，可改用国内 PyPI 镜像，或先用 PyPI JSON 接口取得 wheel 直链后再离线安装。
- 当前没有需要额外安装的编译工具；OpenVINO 为可选后端，OCR 在 CPU 上即可运行。

## 3. 启动 Debug 模式

```powershell
.\.venv\Scripts\python.exe main_debug.py
```

- `src/config.py` 已预置游戏进程名 `SilverPalaceClient-Win64-Shipping.exe`，游戏启动后应用会自动定位它的窗口；如需手动选择，可在设置里清空 `exe` 列表。
- 在任务列表中启动「城市地产收益」可预览当前地产收益（默认只读，不领取）；「咖啡工坊」支持日常、速刷与峰值三种模式（进入游戏内的咖啡工坊后启动，详见[咖啡工坊](coffee.md)）；「红藤卡牌」在卡牌玩法界面启动（默认不领奖，详见[红藤卡牌](cardgame.md)）。这些前台任务运行时会占用真实鼠标，请勿同时启动。
- 任务运行截图保存在 `screenshots/`，每次启动会清理该目录；Debug 模式日志位于 `logs/ok-script.log`。连接恢复事件写入 `logs/ok-spa-events.jsonl`，OCR 异常截图写入 `logs/ocr-failures/`，最多保留 20 张并按分钟限频。全部任务的结构化诊断日志写入 `logs/ok-spa-diagnostics.jsonl`：记录任务启停与一次性任务运行结果、每轮跳过的原因（未在前台、冷却、无帧、未识别到提示等）、关键状态切换、输入调用与模板/OCR 命中统计；高频重复原因会自动限频并记录 `suppressed` 次数。日志按 1 MB 轮转并保留 2 个备份，不记录 OCR 文本、输入文字、截图或绝对路径，写日志失败不会影响任务执行。
- 桌面/开始菜单快捷方式用 `powershell -NoProfile -ExecutionPolicy Bypass -File tools\create_shortcut.ps1` 手动生成。它指向基础 Python 运行时的 `pythonw.exe` 并通过 `tools\run_ok_spa.pyw` 加载虚拟环境依赖，而不是直接运行 `.venv\Scripts\pythonw.exe`：工作区文件带 Low 完整性标签，直接运行会让应用以低完整性启动，导致 WGC 抓屏返回 `E_ACCESSDENIED`、真实鼠标输入被系统拦截。应用启动时不会自动创建或更新快捷方式（ok-script 的两个快捷方式开关每次启动都会被强制关闭）。

## 4. 运行测试

```powershell
.\.venv\Scripts\python.exe run_tests.py
# 或指定测试文件
.\.venv\Scripts\python.exe -m unittest tests.TestMain -v
# 一次跑完单测 + i18n 检查 + 文档严格构建
.\.venv\Scripts\python.exe tools\check.py
```

`run_tests.ps1` 与 `run_tests.py` 等价；若系统执行策略禁止直接运行 `.ps1` 脚本，使用 `.\.venv\Scripts\python.exe run_tests.py` 即可。若已自行激活虚拟环境，也可简写为 `python run_tests.py`。

测试会使用 CPU/OpenVINO 初始化 onnxocr 并对 `tests/images/main.png` 做一次真实 OCR，首次运行需要几秒钟加载模型。测试通过后不依赖真实游戏窗口。

开发期 MCP 默认在 GUI 里开启（仅本机回环地址）。启动应用后可用 `.\.venv\Scripts\python.exe tools\mcp_call.py tasks` 查看注册任务，用 `call run_code` / `wait` 做探测；详见[开发与发布](development.md)。

## 5. 预览文档（可选）

```powershell
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ -r requirements-docs.txt
.\.venv\Scripts\python.exe -m mkdocs serve
```

访问 `http://127.0.0.1:8000/`；严格构建检查使用 `.\.venv\Scripts\python.exe -m mkdocs build --strict`。

## 6. 下一步

- 从正常完整性（中/高）的桌面会话启动应用：真实游戏 WGC 截图已实测可用；窗口消息点击对此游戏无效，当前只配置 `Pynput`/`PyDirect` 前台真实输入，操作时游戏会位于前台并占用鼠标，详见[应用配置](configuration.md)。
- 按[任务开发](tasks.md)添加后续任务与测试。
- 需要发布时推送 `v*` tag，`build.yml` 会打包并通过 GitHub Releases 发布，客户端按 `pyappify.yml` 的 GitHub 源自动更新；Mirror酱需要另外申请资源 ID 与上传 token，接入方法见[开发与发布](development.md)。
