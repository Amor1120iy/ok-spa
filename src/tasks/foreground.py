class ForegroundGuard:
    def _is_foreground(self):  # 前台输入必须能确认目标窗口。
        try:  # 切换设备或关闭窗口时属性读取也可能失败。
            window = self.hwnd  # 每次重新读取当前绑定。
            return bool(window and window.is_foreground() and not self.executor.paused)  # 暂停也拦截输入。
        except Exception:  # 窗口检查失败时跳过本帧。
            return False
