"""Read-only Win32 window probes for the foreground training click guard.

Why this adapter exists (ok-script 3.0.31)
------------------------------------------
``HwndWindow`` (``ok.device.capture_methods.hwnd_window``) publicly exposes
``hwnd``, ``visible``, ``is_foreground()`` and ``bring_to_front()``.  ok-spa
uses those directly to raise and validate the game window.  ok-script 3.0.31
has no public API for the remaining questions the safety guard needs:

* whether the window is still shown and not minimised *right now*
  (``HwndWindow.visible`` is refreshed by a 0.2 s polling thread);
* which top-level window owns a screen point, so a click can be refused when
  another window covers the recognised training target.
  ``win32gui.WindowFromPoint`` is only used internally by
  ``ok.child_session.agent_input``.

Scope, guarantees and removal
-----------------------------
Only ``src/foreground_click.py`` (training clicks) and
``src/compat/ok_script/launcher_click.py`` (official launcher buttons) call
these functions, right before a click.  They never send input and never change
window state.  Every function fails closed: an invalid handle, a missing
Win32 API or a probe exception is reported as "not safe" so the caller refuses
the click.

Remove this adapter when ok-script ships a public hit-test/occlusion query on
``HwndWindow`` (or ``interaction.click`` itself refuses covered targets and
checks visibility); then call the framework API instead.
``TestWindowProbeContract`` in ``tests/TestInputGuard.py`` pins the
ok-script 3.0.31 ``HwndWindow`` attributes the guard relies on.
"""

from __future__ import annotations

_GA_ROOT = 2


def _win32gui():
    import win32gui

    return win32gui


def window_root(hwnd) -> int:
    """Return the top-level (root) window that owns ``hwnd`` (0 when unknown)."""
    try:
        handle = int(hwnd)
    except (TypeError, ValueError):
        return 0
    if handle <= 0:
        return 0
    try:
        root = _win32gui().GetAncestor(handle, _GA_ROOT)
    except Exception:
        root = 0
    return int(root or handle)


def is_window_shown(hwnd) -> bool:
    """Whether ``hwnd`` is a live, visible, non-minimised window right now."""
    try:
        handle = int(hwnd)
    except (TypeError, ValueError):
        return False
    if handle <= 0:
        return False
    try:
        gui = _win32gui()
        return bool(
            gui.IsWindow(handle)
            and gui.IsWindowVisible(handle)
            and not gui.IsIconic(handle)
        )
    except Exception:
        return False


def point_hits_window(root_hwnd, screen_x, screen_y) -> bool:
    """Whether the top-level window under a screen point is ``root_hwnd``.

    ``False`` means the target is covered by another window (or the probe
    failed), so the caller must not click.
    """
    try:
        root = int(root_hwnd)
        point = (int(screen_x), int(screen_y))
    except (TypeError, ValueError):
        return False
    if root <= 0:
        return False
    try:
        hit = int(_win32gui().WindowFromPoint(point) or 0)
    except Exception:
        return False
    if hit <= 0:
        return False
    return window_root(hit) == root
