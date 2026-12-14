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

- 由于 `src/config.py` 里还没有填写游戏进程名与窗口类名，启动后请在界面中从可见窗口列表选择游戏窗口。
- 在任务列表中启动「画面文字扫描」，即可查看当前帧的文字识别结果。
- 任务运行截图保存在 `screenshots/`，每次启动会清理该目录；Debug 模式日志位于 `logs/ok-script.log`。

## 4. 运行测试

```powershell
.\.venv\Scripts\python.exe run_tests.py
# 或指定测试文件
.\.venv\Scripts\python.exe -m unittest tests.TestMain -v
```

`run_tests.ps1` 与 `run_tests.py` 等价；若系统执行策略禁止直接运行 `.ps1` 脚本，使用 `.\.venv\Scripts\python.exe run_tests.py` 即可。若已自行激活虚拟环境，也可简写为 `python run_tests.py`。

测试会使用 CPU/OpenVINO 初始化 onnxocr 并对 `tests/images/main.png` 做一次真实 OCR，首次运行需要几秒钟加载模型。测试通过后不依赖真实游戏窗口。

## 5. 预览文档（可选）

```powershell
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ -r requirements-docs.txt
.\.venv\Scripts\python.exe -m mkdocs serve
```

访问 `http://127.0.0.1:8000/`；严格构建检查使用 `.\.venv\Scripts\python.exe -m mkdocs build --strict`。

## 6. 下一步

- 按[应用配置](configuration.md)确认并填写真实游戏的进程名/窗口类名。
- 按[任务开发](tasks.md)添加后续任务与测试。
- 打包与发布、Mirror酱/自动更新尚未接入：当前仓库只保留测试与文档两个工作流。仓库 <https://github.com/yiboTvT/ok-spa> 已创建，等发布渠道确定后再配置。
