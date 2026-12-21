"""Confirm a child task's target without completing the controller's start."""
import time

import numpy as np

from src import launch_login as login
from src.daily_rewards_reader import RewardsReader, gray, normalize_frame

LOGIN_TIMEOUT = 120
_CHANGED = '子会话已取消、窗口已关闭、失焦或连接已切换'


def cancelled(controller):
    # StartController._cancelled() emits done=True. During confirmation the
    # caller owns the one terminal event, so only read the cancellation flag.
    event = getattr(controller, '_cancel_requested', None)
    requested = event.is_set() if event is not None else login._is_cancelled(controller)
    return requested or login._exit_requested(controller)


def confirm_login(executor, controller, manager, *, fresh, timeout=LOGIN_TIMEOUT,
                  clock=time.monotonic, sleep=time.sleep):
    method, interaction = executor.method, executor.interaction
    frames = getattr(method, '_ok_spa_frames', True)
    window = manager.hwnd_window
    if cancelled(controller) or not getattr(window, 'is_child_session', False):
        return _CHANGED
    window.info(refresh=True)
    signature = window.capture_target_signature
    if not all(signature):
        return _CHANGED
    threshold, cooldown = login._login_settings(executor)
    reader = RewardsReader()
    deadline = clock() + timeout
    previous = last_frame = None
    clicks = 0
    next_click = 0

    def active():
        if cancelled(controller) or manager.hwnd_window is not window or not manager.uses_child_session():
            return False
        window.info(refresh=True)
        return (window.exists and window.capture_target_signature == signature
                and window.is_foreground() and manager.hwnd_window is window
                and executor.method is method and executor.interaction is interaction
                and frames is not None and getattr(method, '_ok_spa_frames', True) is frames
                and manager.uses_child_session() and not cancelled(controller))

    while clock() < deadline:
        if not active():
            return _CHANGED
        if clock() >= deadline:
            break
        frame = login._capture_frame(method.get_frame)
        if not active():
            return _CHANGED
        if clock() >= deadline:
            break
        image = normalize_frame(frame)
        if image is None:
            previous = None
        elif last_frame is not None and np.array_equal(last_frame, image):
            # AgentClient can deserialize identical pixels into new arrays.
            # A duplicate can neither confirm a scene nor trigger another click.
            pass
        elif login._find_login(executor.feature_set, frame, threshold) is not None:
            previous = None
            fresh = True
            if clicks < 2 and clock() >= next_click:
                if not login._can_click(executor) or not active() or clock() >= deadline:
                    return _CHANGED
                if not login._click_login(executor, method):
                    return '子会话登录输入不可用，请检查连接'
                clicks += 1
                next_click = clock() + max(3, cooldown)
        else:
            pixels = gray(image)
            scene = 'world' if reader.world(pixels) else 'menu' if reader.is_menu(pixels) else None
            if not fresh and not scene and np.ptp(pixels) > 12:
                # Existing games can be inside a match. The task recognizer
                # owns that screen. Never use this fallback after seeing login.
                scene = 'existing'
            if scene and scene == previous:
                if not active():
                    return _CHANGED
                if clock() < deadline:
                    return None
                break
            previous = scene
        if image is not None:
            last_frame = image.copy()
        sleep(.35)
    if not active():
        return _CHANGED
    if last_frame is None:
        return '子会话没有有效画面，请检查抓屏连接'
    return '子会话登录超时，未确认大世界或菜单，请检查游戏加载状态'
