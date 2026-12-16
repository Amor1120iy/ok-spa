# 应用配置

应用配置位于 `src/config.py`，主要字段如下。

## 界面与基础信息

- `gui_title`：窗口标题，已确定为 `ok-spa`。
- `gui_icon`：窗口图标，使用 `icons/icon.png` / `icons/icon.ico`（使用项目提供的成品图，见 `icons/README.md`）。
- 源码版换图后运行 `tools/create_shortcut.ps1`，窗口和快捷方式共享任务栏标识。若固定项仍是旧图，请取消固定后从开始菜单重新固定。应用启动时不会自动创建或更新快捷方式，相关开关由 `src/shortcut_policy.py` 在每次启动时强制关闭。
- `config_folder`：用户配置保存目录，默认 `configs/`。
- `screenshots_folder`：任务截图目录，默认 `screenshots/`，程序启动时会清理。
- `version`：源码中为 `dev`；打 tag 发布时由 `build.yml` 从 tag 注入版本号并交给 pyappify 打包。
- `my_app`：全局单例对象 `src.globals.Globals`。
- `links.default`：关于页链接（GitHub 仓库、分享页、FAQ）。
- `global_configs`：注册「Game Launch」全局配置（`src/quick_launch.py` 的 `game_launch_option`）。其中 `Game Path` 用于填写 `SilverPalaceClient-Win64-Shipping.exe`、游戏根目录、`SilverPalaceClient.exe` 或 `SilverPalaceLauncherCN.exe` 的完整路径；留空时依次用当前进程、注册表和默认安装目录自动查找，也支持环境变量 `SILVER_PALACE_GAME_PATH`。同一分组的 `Auto Start When Game Window Is Ready`（默认开启）控制是否自动启动 ok-spa 总开关。

## 启动游戏

- 直接启动 `SilverPalaceClient-Win64-Shipping.exe` 会被游戏自身的启动令牌校验拦截并在几秒内退出。`src/quick_launch.py` 按 [SilverPalaceQuickLaunch](https://github.com/WGecy/SilverPalaceQuickLaunch) 的握手方式创建名为 `SilverPalace_<随机 ID>` 的共享内存段（0x800 字节），写入 AES-CBC 加密的启动令牌 JSON，向游戏传入 `SilverPalace -Key=<加密段名>`；共享内存段会一直保留到游戏进程退出。
- 打开应用不会自动启动游戏或把游戏带到前台。`src/startup_policy.py` 在每次启动时把 ok-script 的「应用启动时自动启动游戏」开关写回 `False`，所以旧配置也不会在打开项目时拉起或前置游戏。打开应用、按右上角 ok-spa 总开关、F9 或自动恢复执行器的无任务启动都会跳过快速启动和窗口前置。
- 只有在用户明确启动游戏，或启动需要游戏的手动任务时，游戏尚未连接才走这套快速启动；已经连接的任务启动不会重复开进程。正在使用 `child_session` 时仍交给 ok-script 原生流程。
- 显式启动游戏前的快速启动检查：`SilverPalaceClient-Win64-Shipping.exe` 已经在后台运行时不会再启动第二个进程，而是把已有窗口从最小化/后台恢复并前置（窗口句柄因最小化丢失时同样适用）。如果恢复窗口失败（例如旧进程正在退出、窗口已销毁），最多等待 20 秒：期间窗口重新可恢复就恢复前置；确认进程已退出则立即拉起新实例；进程仍存活但没有窗口时继续等待，不会重复启动。
- 路径未配置且自动查找失败时会直接提示，不会静默退回到无令牌启动；请在「设置 → Game Launch → Game Path」填写正确路径后重试。

## 自动启动 ok-spa

- ok-script 在游戏窗口最小化或移出屏幕时会自动暂停执行器，但窗口恢复后不会自动恢复。`src/auto_start.py` 每秒检查一次窗口跟踪器的 `hwnd` 与 `pos_valid`：首次识别到可用的游戏窗口，或窗口从最小化/屏外回到可用状态时，如果执行器处于暂停且没有 MCP 独占执行、正在等待启动，就调用与右上角总开关相同的 `StartController.start()`。
- 该行为由「设置 → Game Launch → Auto Start When Game Window Is Ready」控制，默认开启，配置保存在 `configs/Game Launch.json`。关闭后只能手动启动；开启时若窗口已经可用且执行器暂停，也会立即启动一次。
- 仅窗口重新变得可用才会触发自动启动：手动暂停后只要窗口一直可用，就不会被下一个定时检查撤销；需要自动恢复时可先最小化再恢复，或在设置中重新打开该开关。MCP 独占执行或启动尚未完成时不会抢占。

## OCR

```python
'ocr': {
    'lib': 'onnxocr',
    'auto_simplify': True,
    'params': {'use_openvino': True},
}
```

- 使用 ok-script 内置的 onnxocr（PP-OCRv6 小型中英模型），模型随 `onnxocr-ppocrv6` 包提供，不需要另外下载。
- `use_openvino=True` 时在 CPU 上使用 OpenVINO 推理，缓存位于 `cache/openvino`；不可用时会自动回退。

## 模板匹配

```python
'template_matching': {
    'template_folder': os.path.join('assets', 'templates'),
    'default_horizontal_variance': 0.002,
    'default_vertical_variance': 0.002,
    'default_threshold': 0.8,
}
```

- 模板匹配由 ok-script 的 `FeatureSet` 提供，`template_folder` 指向仓库内 `assets/` 下的模板目录，随打包发布一起分发。
- 自动登录使用 `login_title` 模板（`assets/templates/login_title_1920x1080_735_428.png`），由 `ok_templates/0.png` 的真实登录截图（1920×1080）标注后导出，检测框为 `735,428,422,137`。重新取得登录截图后，可用 `ok_templates/run.py` 标注并通过 `FeatureSet.generate_templates` 重新导出。
- 自动跳过剧情按画面宽高比分库：当前 16:9 实拍 `ok_templates/11.png` 的剧情跳过键标注为 `2164,64,87,61`，导出 `assets/templates/skip_button_16x9_2304x1296_2164_64.png`；历史 16:10 保留 `skip_button`（`ok_templates/5.png`，`2158,56,102,84`，2304×1440）。两者都在标注位置附近的小区域搜索，并优先当前宽高比的模板库；这不是全画面无约束匹配。
- 自动收集线索使用 `ok_templates/6.png` 的四个独立标注：`线索收集界面`（`1742,172,218,66`）鉴别界面，`线索`（`668,1012,108,94`）、`线索1`（`1068,1138,134,98`）、`线索2`（`1188,390,116,80`）是同一类线索图标的三个外观样本，而非固定只有三个可点击线索；由 `generate_templates` 导出后仅安装这四张 PNG 到 `assets/templates/`，不改动已有模板。任务先要求界面标记命中，才在同一帧中全屏匹配全部可见线索，并合并多个样本对同一图标的重复命中；每次实际可见数量可以是 1、3、5 或其它数量。
- `default_threshold` 为框架默认阈值；自动登录、自动跳过剧情与自动收集线索任务另有 `Match Threshold` 配置可覆盖。
- 登录仍然只有 1920×1080 的 16:9 标注样本，其他分辨率需校准。剧情跳过、战斗提示及战斗锁定已改按宽高比分库：16:9 用真实 2304×1296 截图标注，覆盖原生 1080p 与 720p；旧 16:10 库只兼容旧形态，不能靠拉伸冒充新样本。

## 模板管理与分组

「模板」页（`ok_templates/`）的分组栏由项目的 `src/template_groups.py` 与 `src/template_groups_ui.py` 提供，在 `main.py`、`main_debug.py`、`web_main.py`、`web_main_debug.py` 启动时挂载到 ok-script 的模板页；不修改安装包内 `ok` 的源码。

界面文案跟随 ok-script 的语言设置：简体中文界面显示分组栏的中文标签与提示，其他语言回退为英文原文。ok-script 自带的 Qt 译文只覆盖框架自身文案，分组栏新增的文案由本项目 `src/template_groups_ui.py` 内置的简体中文翻译提供。

- **新建分组**：选择「新建分组」并输入 1～40 个字符的名称（不能包含控制字符）。创建后页面立即切到新组；此后用模板页截图得到的新模板会直接归入当前组。若要继续收集之前的组，把分组下拉框切回去即可。
- **归档已有模板**：勾选一张或多张模板，选择「移动所选」，再选已有分组或「未分组」。同一模板只属于一个分组；重复移动会从旧组去掉。
- **重命名、删除与筛选**：使用「重命名」「删除分组」管理当前分组；重命名会保留成员和当前筛选，删除分组只解除归档，不删模板文件或 COCO 标注。选择某个分组后，列表和搜索都只在该组内工作；删除当前列表中的模板图片时也会清理旁车中的引用。
- **存储**：分组旁车位于 `ok_templates/template_groups.json`，结构为 `{"version": 1, "groups": {"分组名": ["图片文件名", ...]}}`，使用 UTF-8 原子写入。模板图片和 `coco_annotations.json` 保持 ok-script 原生格式；导出的模板不依赖这个旁车文件。移动、删除或备份 `ok_templates/` 时请一起保留该 JSON。
- **当前基线**：新截图、标注和重新导出的模板以 16:9 实拍为准；从旧 16:10 素材导出的模板不能靠拉伸当作 16:9 样本。

## Windows 运行目标

```python
'windows': {
    'exe': ['SilverPalaceClient-Win64-Shipping.exe'],
    'hwnd_class': 'UnrealWindow',
    'interaction': ['Pynput', 'PyDirect'],
    'capture_method': ['WGC', 'BitBlt_RenderFull', 'BitBlt'],
}
```

- `exe` 已填写实测的《白银之城》PC 客户端进程名 `SilverPalaceClient-Win64-Shipping.exe`（启动器拉起后的游戏进程）。填写后框架会自动定位该进程的可见窗口，无需在界面里手动选择；若想手动选窗口，可在设置中清空该列表。
- 窗口类名实测为 `UnrealWindow`，窗口标题为 `'SilverPalace  '`（末尾带两个空格），客户区 `2304x1440`、无边框全屏。已填写 `hwnd_class: 'UnrealWindow'` 与 `exe` 共同定位；不填写 `title`，避免标题空格或版本变化导致匹配失败。另：不限制 `hwnd_class` 时，ok-script 3.0.23 会对所有可见顶层窗口调用 psutil 读取进程信息，若存在属于已退出进程的残留窗口，会每 0.2 秒刷出大量 `get_exe_by_hwnd ... NoSuchProcess` 日志；填写 `hwnd_class` 可避免这种刷屏。
- `interaction` 为输入方式优先级，只保留 `Pynput`、`PyDirect` 两种前台真实输入，列表第一项 `Pynput` 是默认输入方式。实机测试结论：此游戏不接受窗口消息点击——`PostMessage`/`Genshin` 这类 `WM_LBUTTONDOWN/UP` 消息只能让鼠标悬停的条目变暗，不能改变选中项与右侧详情；即使游戏在前台，投递消息也无效，因此不再放入列表。`Pynput`、`PyDirect` 在游戏位于前台时使用真实鼠标输入，均已实测可切换左侧列表条目。默认用 `Pynput` 时会把游戏窗口带到前台并移动/使用真实鼠标，点击期间会占用前台与鼠标。
- `capture_method` 为截图方式优先级，默认 `WGC` 按窗口句柄抓取画面，失败时依次回退到 `BitBlt_RenderFull`、`BitBlt`。真实《白银之城》窗口上已实测 `WGC` 可用（2304x1440，连续抓帧内容会变化）；若 WGC 不可用而回退 BitBlt，游戏被其他窗口遮挡时可能拿到旧帧，不能直接当成实时画面。注意：调用 WGC 的进程完整性级别不能低于目标游戏：低完整性进程会被系统拒绝（WGC 返回 `E_ACCESSDENIED (0x80070005)`），请以正常完整性（中/高）启动应用。
- `require_bg`、`check_hdr`、`force_no_hdr` 等键不会被 ok-script 3.0.23 读取，已从配置中移除。

- 项目当前不启用后台点击，也不配置 `child_session`；点击一律使用前台真实输入。

## 其他目标与分辨率

- 当前只配置 Windows 桌面：`config` 中没有 `adb` 键，也没有 `browser` 键，启动后不会出现 MuMu 等模拟器设备，也不会尝试连接 adb 服务。注意不要把 `adb` 写成 `'adb': {}`：ok-script 的 `DeviceManager` 按 `adb is None` 判断是否关闭 ADB，空字典会被当成已启用 ADB，于是在没有模拟器时仍会探测本机 MuMu、反复 `adb_connect 127.0.0.1:16384` 并在界面提示“MuMuPlayer 未连接”。
- `resolution_modes` 按启动时的游戏画面检查尺寸：16:9 至少 1280×720，16:10 至少 1280×800，比例容差 1%。已用 2304×1296 真实 16:9 截图做离线识别验证（含 1920×1080 与 1280×720 缩放）；16:10 仍为历史兼容。任务还没有完成整场真机端到端试跑。
- **F9** 默认启动、暂停或恢复，可在设置中修改。**Ctrl+Alt+F8** 取消启动或暂停调度，并清空一次性任务，保留触发任务开关。MCP 独占执行时请用 `stop_task`。
- 打开应用只显示它自己的窗口，不会启动、恢复或前置游戏，框架的「应用启动时自动启动游戏」选项在每次启动时被强制关闭并保存。点击任务列表中的手动任务并启动成功后，才会把游戏窗口自动带到前台（即使应用当前在前台也无需再手动切回游戏），需要时先快速启动游戏。右上角 ok-spa 总开关、F9、自动启动和触发任务的开启/关闭开关都不会主动切换窗口；触发任务开关只启停后台轮询，游戏在前台时才会生效。
- 自动登录、自动跳过剧情、自动收集线索、自动化解与自动闪避在识别前和输入前均检查游戏焦点。失焦、窗口状态未知或执行器暂停时跳过操作，回到游戏后重新识别。自动收集线索只有界面标记命中后才寻找线索，且始终只点击可见线索模板的中心，不点击固定坐标。自动战斗不做寻路、不按移动键；默认 `Auto Lock=False`，只有手动锁定目标，并同时识别到简化战斗 HUD 与已锁定准星后才长按鼠标左键。HUD 门控用固定位置的实拍锚点做灰度高通归一化相关：16:9 必须同时命中右侧战斗图例与底部玩家状态条左侧静态段（阈值均 0.65），旧 16:10 只校验右侧旧版图例；探索、剧情、登录或菜单画面缺锚点时会立即释放左键、不按锁定键，且不享受失锁宽限。已锁定准星除亮白短条形状分（默认 0.72）外，还须在同一候选位置 ±8 像素内通过灰度高通轮廓相关（阈值 0.60），防止行走或剧情中的亮物误触发。视觉模块按帧宽高比选模板库：16:9 使用实拍的更小锁定白条、化解/闪避小键帽和怪身亮点，16:10 保留旧模板；两库的化解/闪避图标匹配前均先做 `σ=0.5` 高斯预模糊抑制压缩噪点，再做 `σ=1.5` 高斯高通与归一化相关并映射回原帧。16:9 待锁定圆点从第 10、7 帧等真实样本导出，检测仍会检查峰值亮度、灰度中性度、亮斑面积、最大尺寸与填充率，过滤橙色界面按钮、文字、场景高光与锁定准星；命中后按一次 `Lock Button`（默认中键），确认锁定且 HUD 可见后再长按左键。在 HUD 持续可见时，锁定准星短暂消失才在 `Lock Loss Grace (s)`（默认 1.5 秒，可设 0–10 秒）内继续按住并刷新宽限；HUD 消失立即释放且不等待宽限，持续超过宽限、无画面、失焦、暂停、关闭或销毁任务时也会释放左键。化解与闪避分别匹配右键＋「化解」或 Shift＋「闪避」的图标形状，不再经过 OCR 文字；默认只在中央战斗提示带 `Left=0.42, Top=0.62, Right=0.58, Bottom=0.76` 内匹配，避开上方菜单与退出确认弹窗。旧配置里保存的宽区域 `(0.2, 0.25, 0.8, 0.8)` 会自动迁移为默认带，自定义的其他区域保持不变。任务通过 `src/combat_input.py` 协调：收到提示先松开长按左键，执行右键或闪避，动作结束（含异常）后重新确认前台、提示状态与当前帧的 HUD，只有 HUD 仍可见才立即按住左键并开启新的失锁宽限，否则保持释放。搜索区域、匹配阈值、冷却与锁定参数均可在任务配置中调整。
- 窗口断开时由后台监视器指数退避刷新连接，最多每 30 秒重试一次；不会拉起游戏、覆盖用户暂停，也不会干扰 MCP 独占执行。重新绑定后写入连接事件日志。

## 任务注册

```python
'onetime_tasks': [
    ['src.tasks.AutoDailyTask', 'AutoDailyTask'],        # 一次性前台任务：一键日常（当前仅城市地产）
    ['src.tasks.AutoEstateTask', 'AutoEstateTask'],
    ['src.tasks.AutoCardGameTask', 'AutoCardGameTask'],  # 一次性前台任务：红藤卡牌（默认不领奖）
    ['src.tasks.AutoCoffeeTask', 'AutoCoffeeTask'],      # 一次性前台任务：咖啡工坊（默认日常模式）
],
'trigger_tasks': [
    ['src.tasks.AutoLoginTask', 'AutoLoginTask'],      # 触发任务：识别到登录界面时点击屏幕进入游戏
    ['src.tasks.AutoSkipStoryTask', 'AutoSkipStoryTask'],  # 触发任务：识别到剧情跳过按钮时点击跳过
    ['src.tasks.AutoCollectCluesTask', 'AutoCollectCluesTask'],  # 触发任务：在线索收集界面内点击可见线索
    ['src.tasks.AutoResolveTask', 'AutoResolveTask'],  # 常驻触发任务：出现「化解」提示时自动右键
    ['src.tasks.AutoDodgeTask', 'AutoDodgeTask'],      # 常驻触发任务：出现「闪避」提示时自动按 Shift
],
```

`AutoDailyTask` 是一次性前台任务，当前仅运行城市地产普通收益并共用其守卫与配置，成功还要求确认返回主界面且没有未确认守卫（见[一键日常](daily.md)）。`AutoEstateTask` 是一次性任务，默认只读预览地产收益；`AutoCoffeeTask` 与 `AutoCardGameTask` 也是一次性前台任务，不要同时启动（分别见[咖啡工坊](coffee.md)与[红藤卡牌](cardgame.md)）。`trigger_tasks` 中的任务以 `TriggerTask` 形式常驻轮询，可在任务界面开启、关闭或调整参数（见[任务开发](tasks.md)）。`AutoLoginTask`、`AutoSkipStoryTask` 与 `AutoCollectCluesTask` 默认启用且不设置 `trigger_branch`，显示在「触发任务」列表顶层；`AutoResolveTask` 与 `AutoDodgeTask` 默认启用，均设置 `trigger_branch = "Combat Assist"`，因此在「触发任务」列表的「辅助战斗」分支里各显示一行及独立开关。展开或折叠分支不会改变开关状态。

## 开发期 MCP

```python
'mcp': {
    'enabled': True,
    'port': 8765,
    'artifact_directory': 'logs/mcp',
    'retention_days': 7,
}
```

- 这是 ok-script 内置的本地开发调试接口，只监听 `127.0.0.1`，连接信息（url、pid、token）写在 `logs/mcp/connections/<pid>-<port>.json`，`logs/` 不会提交；普通用户玩游戏不需要它。
- 开发代理按仓库根目录 [`AGENTS.md`](https://github.com/yiboTvT/ok-spa/blob/main/AGENTS.md) 的约定，用 `tools/mcp_call.py` 通过 MCP 做截图、OCR/状态探测、热重载任务和试跑；细节与安全注意事项见[开发与发布](development.md)。
- 开启后 GUI 运行期间本地会多一个 MCP 端口；不想开时把 `enabled` 改为 `False` 后重启即可。测试/CI 使用 `TaskTestCase`，不会自动启动 MCP。

## 打包、发布与自动更新

- `pyappify.yml`：Windows 独立安装包配置（`uac: true`、`main.py`、`--no-deps`、`use_pythonw`、`show_add_defender`），当前只启用 **GitHub Releases** 更新源。
- `.github/workflows/build.yml`：推送 `v*` tag 时在 `windows-latest` 上安装锁定依赖、运行测试、用 `pyappify-action` 打包（`package_update: true`）并把产物发布到 GitHub Releases；`APP_VERSION` 由 tag 去掉前缀 `v` 得到。
- 自动更新使用打包产物里的 `pyappify-package.json` / `app.json` 与 Release 中的 update 索引/全量增量包；**源码运行或 `main_debug.py` 不会自更新**。
- GitHub 镜像站：在关于页的 App update 卡片里填写 GitHub Mirror（镜像前缀如 `https://gh-proxy.com/`，或含 `{url}` 的完整模板）后，应用内的更新索引、增量包与全量包下载都会改走该镜像；留空则直连 GitHub。该输入框就在版本检查/下载按钮下方、更新日志上方，保存在 `configs/update_mirror.json`，不占用设置页条目。版本列表查询仍走 `api.github.com`（镜像一般不代理 API），API 不可用时回退的最新版索引下载同样走镜像；镜像不支持 HTTP Range 时自动回退全量下载。该设置只影响应用内更新（`ok-spa-updater.cmd` 独立更新脚本不在内），修改后无需重启即可对下一次下载生效；也可用环境变量 `OK_SPA_UPDATE_MIRROR` 临时覆盖（设为 `direct` 关闭）。镜像为第三方服务，可用性与文件完整性由所填镜像负责。
- Mirror酱尚未开通：没有资源 ID 与上传凭据，`pyappify.yml` 里没有加 mirrorchyan 源，相关上传工作流在未配置 `vars.MIRRORCHYAN_RID` 时自动跳过；以后开通再按 `docs/development.md` 接入。

## 尚未配置的内容

- 社区链接。
- Mirror酱资源 ID 与上传 token（`vars.MIRRORCHYAN_RID` / `secrets.MirrorChyanUploadToken`）。
