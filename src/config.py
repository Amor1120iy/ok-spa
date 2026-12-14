# ok-spa 应用配置（基于官方 ok-script-app 模板初始化）
from ok import ConfigOption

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

# 全局配置示例：后续加真实快捷键时，在任务里用 get_global_config('...') 读取
key_config_option = ConfigOption('Game Hotkey Config', {
    'Echo Key': 'q',
    'Liberation Key': 'r',
    'Resonance Key': 'e',
    'Tool Key': 't',
}, description='In Game Hotkey for Skills')

config = {
    'custom_tasks': True,  # 允许在界面里新建、编辑自定义任务
    'debug': False,
    'gui': gui_config,
    'config_folder': 'configs',
    'global_configs': [key_config_option],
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
        # 尚未确认白银之城的进程名与窗口类名，这里先不填；
        # 不填时 ok-script 会列出所有可见窗口，由你在界面里选择。
        # 确认后取消注释并改成实际值即可：
        # 'exe': ['SilverPalace.exe'],
        # 'hwnd_class': '...',
        'interaction': ['Pynput', 'PostMessage', 'Genshin', 'PyDirect', 'ForegroundPostMessage'],
        'capture_method': ['WGC', 'BitBlt_RenderFull', 'BitBlt'],
        'check_hdr': False,
        'force_no_hdr': False,
        'require_bg': True,
    },
    'adb': {},  # 不使用模拟器 / Android 设备
    'start_timeout': 120,
    # 暂不设置 supported_resolution：首期只做画面文字扫描，不对分辨率做额外限制；
    # 真机确认游戏可用的宽高比与最小分辨率后再补充。
    'screenshots_folder': 'screenshots',  # 任务运行时保存的截图，启动时会清理
    'gui_title': 'ok-spa',  # 窗口标题；品牌名「白银之城助手」尚待确认
    'version': version,
    'my_app': ['src.globals', 'Globals'],
    'onetime_tasks': [
        ['src.tasks.ScreenReadTask', 'ScreenReadTask'],
        ['ok', 'DiagnosisTask'],
    ],
    'trigger_tasks': [],
}
