"""后台输入后端下的导航输入适配（仿 Els00Qan/ok-sp）。

``CursorSyncBackground`` 只覆盖点击与鼠标长按：键盘仍走 ``PostMessage``，
镜头转向也只投递 ``WM_MOUSEMOVE`` 窗口消息。游戏转动镜头依赖真实的鼠标
相对位移，而且游戏位于后台时会忽略镜头与移动消息，所以 Els 的做法是：
导航（转视角、按住移动键）前先把游戏窗口切回真实前台，再用真实鼠标/键盘
输入；菜单点击和战斗按键仍可留在后台后端。

切回前台之前还要先撤销后台点击伪造的激活状态：按真实失活的顺序补发
``WM_ACTIVATEAPP(FALSE)`` 与 ``WM_ACTIVATE(WA_INACTIVE)``（仿 Alt+Tab 回来），
否则引擎在真正激活时可能不再捕获鼠标，光标常显、镜头不跟随。

核实依据（ok-script==3.0.31）：

- ``BaseInteraction`` 没有“确保窗口位于前台 + 发送真实键鼠”的组合入口；
  ``CursorSyncBackground`` 是当前选中的交互后端，任务自己的
  ``task.send_key`` 会继续走它的 ``PostMessage`` 路径。
- 框架的 ``PynputInteraction`` / ``PyDirectInteraction`` 在窗口失焦时
  ``clickable()`` 返回 False，``send_key_up`` 也会跳过释放；导航期间用户
  切走窗口时可能留下按住的移动键，因此释放必须不依赖前台状态。

这是项目级适配，统一收敛在 ``src/compat/ok_script``；契约守卫与行为测试见
``tests/TestNavigationForeground.py``。移除条件：ok-script 在后台交互后端内
提供可用的真实前台导航输入（或游戏接受窗口消息转向/移动）。
"""
from __future__ import annotations

import threading
import time

from src.compat.ok_script.interactions import is_cursor_sync_interaction

#: 切回前台后等待窗口真正激活的时间（Els 在抢回前台后等待 0.10 秒）。
FOREGROUND_SETTLE_SECONDS = 0.10

_held_lock = threading.RLock()
_held_keys: set[str] = set()


def uses_foreground_navigation(task):
    """当前任务是否使用 CursorSyncBackground，需要导航时切回真实前台。"""
    interaction = getattr(getattr(task, "executor", None), "interaction", None)
    return is_cursor_sync_interaction(interaction)


def ensure_navigation_foreground(task, message):
    """确保游戏窗口位于真实 OS 前台；失败时抛出带场景的 ``message``。"""
    try:
        window = task.hwnd
    except Exception as exc:
        raise RuntimeError(message) from exc
    if window is None or not callable(getattr(window, "is_foreground", None)):
        raise RuntimeError(message)
    _release_spoofed_activation(task)
    try:
        if window.is_foreground():
            return
        brought = window.bring_to_front()
        time.sleep(FOREGROUND_SETTLE_SECONDS)
    except Exception as exc:
        raise RuntimeError(message) from exc
    if not window.is_foreground() or brought is False:
        raise RuntimeError(message)


def _release_spoofed_activation(task):
    """切回前台前撤销后台点击伪造的激活状态（仿 Alt+Tab 的失活→激活顺序）。"""
    interaction = getattr(getattr(task, "executor", None), "interaction", None)
    release = getattr(interaction, "release_spoofed_activation", None)
    if callable(release):
        try:
            release()
        except Exception:
            pass


def _normalize(key):
    return str(key).strip().lower()


def _controller():
    from pynput import keyboard

    return keyboard.Controller()


def press_navigation_key(task, key, message):
    """切回真实前台后按住 ``key``，直到 ``release_navigation_key`` 释放。"""
    ensure_navigation_foreground(task, message)
    normalized = _normalize(key)
    with _held_lock:
        if normalized in _held_keys:
            return
        _controller().press(key)
        _held_keys.add(normalized)


def release_navigation_key(key):
    """释放导航按键：不检查前台，窗口失焦或任务取消时也要抬起。"""
    normalized = _normalize(key)
    with _held_lock:
        if normalized not in _held_keys:
            return
        try:
            _controller().release(key)
        finally:
            _held_keys.discard(normalized)


def hold_navigation_key(task, key, seconds, message, after_sleep=0.0):
    """切回真实前台后真实按住 ``key`` 约 ``seconds`` 秒并释放。"""
    press_navigation_key(task, key, message)
    try:
        time.sleep(max(0.0, float(seconds)))
    finally:
        release_navigation_key(key)
    if after_sleep:
        time.sleep(max(0.0, float(after_sleep)))
