# ok-spa 应用配置（基于官方 ok-script-app 模板初始化）

version = "dev"
# version 保持 dev，由打包流程在发布时注入版本号

gui_config = {
    'type': 'qt',
    'window_size': {
        'width': 1200,
        'height': 800,
        'min_width': 600,
        'min_height': 450,
    },
}

config = {
    'custom_tasks': True,  # 允许在界面里新建、编辑自定义任务
    'debug': False,
    'gui': gui_config,
    'config_folder': 'configs',
    'global_configs': [],
    'gui_icon': 'icons/icon.png',
    'wait_until_before_delay': 0,
    'wait_until_check_delay': 0,
    'wait_until_settle_time': 0,
    'ocr': {  # 使用 ok-script 自带的 onnxocr（PP-OCRv6）
        'lib': 'onnxocr',
        'auto_simplify': True,
        'params': {
            'use_openvino': True,
        },
    },
    'windows': {  # 目标为 Windows 桌面游戏
        # 《白银之城》PC 客户端进程名（启动器拉起后运行的 Shipping 进程）。
        # 设置后 ok-script 会自动定位该进程的可见窗口，无需在界面里手动选窗口。
        'exe': ['SilverPalaceClient-Win64-Shipping.exe'],
        # 窗口类名实测为 UnrealWindow、窗口标题为 'SilverPalace  '（末尾带两个空格）。
        # 同时限定窗口类名：否则框架会对所有可见顶层窗口调用 psutil 读进程信息，
        # 一旦有残留窗口属于已退出进程就会每 0.2 秒刷出大量错误日志。
        'hwnd_class': 'UnrealWindow',
        # 实机测试结论：此游戏不接受窗口消息点击（PostMessage 只产生悬停态，前台也一样不触发选中），
        # 只能在游戏位于前台时用真实鼠标输入；Pynput / PyDirect 都已实测能切换左侧列表条目。
        # 默认 Pynput（真实输入、无需管理员）；它会抢前台，点击期间会占用鼠标。
        # 本项目只支持前台点击：PostMessage 等窗口消息方式对此游戏无效，不再放入输入优先级列表。
        'interaction': ['Pynput', 'PyDirect'],
        # 默认截图方式：优先 WGC 按窗口句柄后台抓取画面，失败时回退 GetWindowDC/BitBlt。
        # 注意：BitBlt 回退在游戏被遮挡时可能拿到旧帧；WGC 不可用的机器需保持游戏可见。
        'capture_method': ['WGC', 'BitBlt_RenderFull', 'BitBlt'],
    },
    'adb': {},  # 不使用模拟器 / Android 设备
    'start_timeout': 120,
    # 实测游戏客户区为 2304x1440（16:10）。首期任务与两个战斗触发任务都使用
    # 相对比例坐标；这里把支持范围限定为 16:10 且不低于 1280x800，
    # 超出范围时由框架提示/阻止启动任务，避免用错误画面布局跑任务。
    'supported_resolution': {
        'ratio': '16:10',
        'min_size': (1280, 800),
        'force_ratio': True,
    },
    'screenshots_folder': 'screenshots',  # 任务运行时保存的截图，启动时会清理
    'gui_title': 'ok-spa',  # 窗口标题（品牌名已确定为 ok-spa）
    'version': version,
    # 关于页面链接
    'links': {
        'default': {
            'github': 'https://github.com/yiboTvT/ok-spa',
            'share': 'Download from https://github.com/yiboTvT/ok-spa',
            'faq': 'https://github.com/yiboTvT/ok-spa#readme',
        }
    },
    # 本地开发调试 MCP（仅绑定 127.0.0.1，token 写在 logs/mcp/connections 下）。
    # 开发代理（见 AGENTS.md / tools/mcp_call.py）用它执行探测、重载与截图；
    # 不进行开发时可把 enabled 改为 False，普通任务运行不依赖 MCP。
    'mcp': {
        'enabled': version == 'dev',  # 发布构建注入版本号，开发接口默认关闭
        'port': 8765,
        'artifact_directory': 'logs/mcp',
        'retention_days': 7,
    },
    # 自动更新由 pyappify 打包产物读取 pyappify.yml 中的 update.sources 实现：
    # - GitHub Releases：仓库 tag 发布后自动检查更新，无需额外配置；
    # - Mirror酱：当前未开通（无资源 ID 与上传凭据），因此 pyappify.yml 只启用
    #   GitHub Releases 源；以后开通后在 pyappify.yml 增加 mirrorchyan 源、
    #   在 GitHub 仓库配置 vars.MIRRORCHYAN_RID / secrets.MirrorChyanUploadToken，
    #   并在这里取消注释 resource ID。
    # 'mirrorchyan_rid': 'ok-spa',
    'my_app': ['src.globals', 'Globals'],
    'onetime_tasks': [
        ['src.tasks.ScreenReadTask', 'ScreenReadTask'],
        ['ok', 'DiagnosisTask'],
    ],
    'trigger_tasks': [
        ['src.tasks.AutoResolveTask', 'AutoResolveTask'],  # 常驻触发任务：出现「化解」提示时自动右键
        ['src.tasks.AutoDodgeTask', 'AutoDodgeTask'],  # 常驻触发任务：出现「闪避」提示时自动按 Shift
    ],
}
