"""Guarded real mouse clicks for training screens that ignore window messages.

The training category tabs only react to the default foreground backends
(Pynput / PyDirect): a ``PostMessage`` click plays the click sound but does not
switch the tab.  This module sends one real left click for an explicitly
confirmed training target through ok-script's public ``task.click`` (which
delegates to ``executor.interaction.click`` and performs the real input).

ok-spa itself only adds the safety checks that ``interaction.click`` does not
perform: the task must not be stopped, the user must not be holding an input,
the game window must be visible and own the foreground, and the target point
must not be covered by another window.  Raising the game window goes through
ok-script's public ``HwndWindow.bring_to_front()``; the cursor is positioned by
the framework's ``move``/``click`` (which also support ``move_back=True`` when
a caller needs the old cursor position restored).  This module sends no raw
Win32 mouse events and never moves the cursor itself.
"""

from __future__ import annotations

import time

from src.compat.ok_script import window_probe
from src.compat.ok_script.interactions import is_foreground_interaction
from src.daily_rewards import TaskRewardsSession
from src.frame_geometry import (
    ASPECT_RATIO,
    ASPECT_TOLERANCE,
    CAPTURE_WITH_TITLE_BAR,
    CLIENT_LEFT,
    CLIENT_TOP,
    REF_HEIGHT,
    REF_WIDTH,
)
from src.input_guard import held_user_controls


class ForegroundClickError(RuntimeError):
    """The foreground click was not sent because its safety checks failed."""


def normalized_to_raw_point(point, raw_shape, geometry=None):
    """Map a 1920x1080 training coordinate back to the captured frame.

    ``training_flow.normalize_frame`` strips the top 52 rows from a
    1924x1134 capture before resizing it; other 16:9 captures are only scaled.
    When ``geometry`` carries a letterbox content rect, the point is mapped
    into that rect of the client area instead of the whole frame.
    """
    try:
        x, y = float(point[0]), float(point[1])
        height, width = int(raw_shape[0]), int(raw_shape[1])
    except (TypeError, ValueError, IndexError) as error:
        raise ForegroundClickError("未获取到历练画面的原始尺寸，未切换前台点击") from error
    if (
        not (0 <= x <= REF_WIDTH and 0 <= y <= REF_HEIGHT)
        or width <= 0
        or height <= 0
    ):
        raise ForegroundClickError("历练点击坐标超出标定画面，未切换前台点击")
    if geometry is not None:
        left, top, right, bottom = geometry.content_rect
        origin_x = CLIENT_LEFT if (height, width) == CAPTURE_WITH_TITLE_BAR else 0
        origin_y = CLIENT_TOP if (height, width) == CAPTURE_WITH_TITLE_BAR else 0
        return (
            origin_x + left + x * (right - left) / REF_WIDTH,
            origin_y + top + y * (bottom - top) / REF_HEIGHT,
        )
    if (height, width) == CAPTURE_WITH_TITLE_BAR:
        return x * width / REF_WIDTH, CLIENT_TOP + y
    if abs(width / height - ASPECT_RATIO) > ASPECT_TOLERANCE:
        raise ForegroundClickError("历练原始画面不是 16:9，未切换前台点击")
    return x * width / REF_WIDTH, y * height / REF_HEIGHT


def _prepare(task, point, raw_shape, geometry=None):
    """Resolve the foreground interaction and the raw/screen click points."""
    if task.exit_is_set():
        raise ForegroundClickError("任务已停止，未向历练界面发送前台点击")
    try:
        interaction = task.executor.interaction
    except AttributeError as error:
        raise ForegroundClickError("无法获取前台交互后端，未向历练界面发送真实点击") from error
    if not is_foreground_interaction(interaction):
        # The experimental PostMessage backend cannot switch training tabs,
        # and ChildSession/other backends use their own session click path.
        raise ForegroundClickError(
            "当前输入后端不是默认前台键鼠（Pynput/PyDirect），无法切换历练分类页签，未发送真实点击"
        )
    window = task.hwnd
    hwnd = int(getattr(window, "hwnd", 0) or 0)
    if hwnd <= 0:
        raise ForegroundClickError("未确认游戏窗口，未向历练界面发送前台点击")
    if not window_probe.is_window_shown(hwnd):
        raise ForegroundClickError("游戏窗口已隐藏或最小化，未向历练界面发送前台点击")
    capture = getattr(interaction, "capture", None)
    get_abs = getattr(capture, "get_abs_cords", None)
    if not callable(get_abs):
        raise ForegroundClickError("无法将历练点击换算为屏幕坐标，未切换前台")
    x, y = normalized_to_raw_point(point, raw_shape, geometry)
    raw_x, raw_y = int(round(x)), int(round(y))
    screen = get_abs(raw_x, raw_y)
    screen_x, screen_y = int(screen[0]), int(screen[1])
    return window, hwnd, raw_x, raw_y, (screen_x, screen_y)


def click_training_point(task, point, raw_shape, geometry=None):
    """Raise the game and send one real left click at a 1920x1080 UI point.

    Callers must have just recognised ``point`` on a fresh frame.  The helper
    rechecks stop/user-input/focus/occlusion state directly because the
    ordinary background guard deliberately does not require OS foreground
    while only posting keys.  The click itself goes through ok-script's public
    ``task.move`` + ``task.click`` (-> ``executor.interaction.click``) for the
    default foreground backends only; any failed check raises
    ``ForegroundClickError`` without sending input.
    """
    try:
        window, hwnd, raw_x, raw_y, screen = _prepare(task, point, raw_shape, geometry)
    except ForegroundClickError:
        raise
    except Exception as error:
        raise ForegroundClickError(f"无法准备历练前台点击（{type(error).__name__}），未发送") from error
    root = window_probe.window_root(hwnd)

    def refuse_if_unsafe():
        if task.exit_is_set():
            raise ForegroundClickError("任务已停止，未向历练界面发送前台点击")
        held = held_user_controls()
        if held:
            raise ForegroundClickError(
                "用户正在使用输入（" + ", ".join(held) + "），未向历练界面发送真实点击")
        if not window_probe.is_window_shown(hwnd):
            raise ForegroundClickError("游戏窗口已隐藏或最小化，未向历练界面发送前台点击")
        if not window.is_foreground():
            raise ForegroundClickError("游戏失去前台焦点，未向历练界面发送真实点击")
        if not window_probe.point_hits_window(root, screen[0], screen[1]):
            raise ForegroundClickError("历练界面目标被其他窗口遮挡，未发送真实点击")

    try:
        if task.exit_is_set():
            raise ForegroundClickError("任务已停止，未向历练界面发送前台点击")
        held = held_user_controls()
        if held:
            raise ForegroundClickError(
                "用户正在使用输入（" + ", ".join(held) + "），未向历练界面发送真实点击")
        if not window_probe.is_window_shown(hwnd):
            raise ForegroundClickError("游戏窗口已隐藏或最小化，未向历练界面发送前台点击")
        if not window.is_foreground():
            # Public framework API: restores a minimised window and raises it.
            if not window.bring_to_front() or not window.is_foreground():
                raise ForegroundClickError("无法将游戏切到前台，未向历练界面发送真实点击")
        refuse_if_unsafe()
        # Same hover / hold / post-click waits as TaskRewardsSession.click so
        # heavy training pages do not lose the click between render frames.
        task.move(raw_x, raw_y)
        time.sleep(TaskRewardsSession.CLICK_HOVER_SECONDS)
        refuse_if_unsafe()
        task.click(
            raw_x,
            raw_y,
            down_time=TaskRewardsSession.CLICK_HOLD_SECONDS,
            after_sleep=TaskRewardsSession.CLICK_AFTER_SLEEP,
        )
    except ForegroundClickError:
        raise
    except Exception as error:
        raise ForegroundClickError(f"历练前台点击失败（{type(error).__name__}）") from error
