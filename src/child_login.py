"""Only take over a fresh child launch or a positively identified title screen."""
import time

from src import launch_login as login
from src.daily_rewards_reader import RewardsReader, gray, normalize_frame


def confirm_login(executor, controller, manager, *, fresh, timeout=120,
                  clock=time.monotonic, sleep=time.sleep):
    method, interaction = executor.method, executor.interaction
    threshold, cooldown = login._login_settings(executor)
    reader = RewardsReader()
    deadline = clock() + timeout
    previous = last_frame = None
    clicks = 0
    next_click = 0

    def active():
        return (not login._is_cancelled(controller) and not login._exit_requested(controller)
                and manager.uses_child_session() and executor.method is method
                and executor.interaction is interaction
                and getattr(method, '_ok_spa_frames', True) is not None)

    while clock() < deadline:
        if not active():
            return '子会话已取消或连接已切换'
        frame = login._capture_frame(method.get_frame)
        if not active() or clock() >= deadline:
            break
        image = normalize_frame(frame) if frame is not last_frame else None
        if image is None:
            previous = None
        elif login._find_login(executor.feature_set, frame, threshold) is not None:
            previous = None
            if clicks < 2 and clock() >= next_click:
                if not login._can_click(executor) or not active() or not login._click_login(executor, method):
                    return '子会话登录输入不可用，请检查连接'
                clicks += 1
                next_click = clock() + max(3, cooldown)
        elif not fresh and not clicks:
            # Allow users to resume an existing card or coffee run in place.
            return None
        else:
            pixels = gray(image)
            scene = 'world' if reader.world(pixels) else 'menu' if reader.is_menu(pixels) else None
            if scene and scene == previous and active():
                return None
            previous = scene
        if image is not None:
            last_frame = frame
        sleep(.35)
    if not active():
        return '子会话已取消或连接已切换'
    if last_frame is None:
        return '子会话没有有效画面，请检查抓屏连接'
    return '子会话登录超时，未确认大世界或菜单，请检查游戏加载状态'
