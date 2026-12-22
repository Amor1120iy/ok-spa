"""System notifications for ok-spa toggled by the Start/Stop hotkey.

The run bar already shows the executor state inside the window, so clicking
its button needs no extra feedback.  When the same toggle comes from the
global Start/Stop hotkey (F9 by default) the ok-spa window is often in the
background; a tray notification then tells the user whether ok-spa ended up
on or off.

Only the hotkey path is announced.  Clicking the run bar button keeps the
framework's original behavior and sends no notification.

The toggle decision is derived from the executor/start-controller public state
(``exclusive_owner``, ``paused`` and ``StartController.starting``) instead of
reaching into ``RunBar._state`` / ``_compute_state()``.  The notifier is
registered in ``src.compat.ok_script.run_registry`` rather than stored as an
attribute on the framework's run bar, and :meth:`RunToggleNotifier.install`
first validates the ok-script 3.0.31 run-bar contract
(``run_bar_contract_issues``) so a renamed signal fails with a logged reason.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject

from ok import Logger
from ok.core.events import communicate
from src.compat.ok_script.run_controls_adapter import run_bar_contract_issues
from src.compat.ok_script.run_registry import (
    run_state_notifier_for,
    set_run_state_notifier,
)
from src.ui_text import tr

logger = Logger.get_logger(__name__)

_PENDING_START = "start"
_PENDING_CANCEL = "cancel"


def _current_executor():
    from ok import og

    return getattr(og, "executor", None)


def _current_start_controller():
    from ok import og

    app = getattr(og, "app", None)
    return getattr(app, "start_controller", None)


class RunToggleNotifier(QObject):
    """Announce the resulting executor state after the Start/Stop hotkey.

    ``run_bar.toggle_requested`` normally calls ``run_bar.toggle_executor``
    directly.  :meth:`install` moves that connection here so the hotkey action
    can be observed; the actual start/pause/cancel work still happens in the
    run bar.
    """

    def __init__(
        self,
        run_bar,
        notify_system: Callable[..., bool],
        *,
        executor: Callable[[], object | None] | None = None,
        controller: Callable[[], object | None] | None = None,
        translate: Callable[[str, str], str] | None = None,
        title: str = "ok-spa",
    ):
        super().__init__(run_bar)
        self._run_bar = run_bar
        self._notify_system = notify_system
        self._executor = executor if executor is not None else _current_executor
        self._controller = (
            controller if controller is not None else _current_start_controller
        )
        self._translate = translate or tr
        self._title = title or "ok-spa"
        self._pending: str | None = None
        self._installed = False
        self._disposed = False

    # -- installation ---------------------------------------------------------

    def install(self) -> bool:
        if self._installed or self._disposed:
            return self._installed
        issues = run_bar_contract_issues(self._run_bar)
        if issues:
            logger.error(
                "Run bar hotkey notifications unavailable: ok-script 3.0.31 "
                f"RunBar contract mismatch: {'; '.join(issues)}"
            )
            return False
        signal = self._run_bar.toggle_requested
        original = getattr(self._run_bar, "toggle_executor", None)
        if original is None:
            logger.warning("Run bar has no toggle_executor; hotkey state notifications are unavailable.")
            return False
        try:
            signal.disconnect(original)
        except (RuntimeError, TypeError):
            logger.error(
                "Run bar toggle_requested is not connected to toggle_executor; "
                "hotkey state notifications were not installed."
            )
            return False
        signal.connect(self._on_hotkey)
        communicate.executor_paused.connect(self._on_executor_paused)
        communicate.starting_emulator.connect(self._on_starting_emulator)
        self._installed = True
        return True

    def dispose(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        self._pending = None
        set_run_state_notifier(self._run_bar, None)
        if not self._installed:
            return
        communicate.executor_paused.disconnect(self._on_executor_paused)
        communicate.starting_emulator.disconnect(self._on_starting_emulator)
        try:
            self._run_bar.toggle_requested.disconnect(self._on_hotkey)
        except (RuntimeError, TypeError):
            pass

    # -- hotkey handling ------------------------------------------------------

    def _on_hotkey(self) -> None:
        if self._disposed:
            return
        bar = self._run_bar
        action = None
        try:
            action = self._hotkey_action()
        except Exception:
            logger.exception("Could not read the run state for the hotkey notification")
        if action in (None, "disabled"):
            return
        if action == "pause":
            self._toggle(bar)
            if self._is_paused():
                self._announce(False)
            return
        if action == "cancel":
            if self._pending is None:
                self._pending = _PENDING_CANCEL
            self._toggle(bar)
            return
        if action == "start":
            self._pending = _PENDING_START
            self._toggle(bar)
            if self._pending == _PENDING_START:
                if not self._is_paused():
                    self._settle(True)
                elif not self._launch_in_progress():
                    # The toggle did not start anything (e.g. the executor was
                    # paused again externally); don't wait for a launch event.
                    self._pending = None
            return
        # Any other state (e.g. upstream renamed the button actions): keep F9 working.
        self._toggle(bar)

    def _hotkey_action(self) -> str | None:
        """Mirror ``compute_run_state`` from the public run state."""
        executor = self._executor()
        if executor is None:
            return None
        if getattr(executor, "exclusive_owner", None) is not None:
            return "disabled"
        if self._launch_in_progress():
            return "cancel"
        if bool(getattr(executor, "paused", True)):
            return "start"
        return "pause"

    def _launch_in_progress(self) -> bool:
        controller = self._controller()
        return bool(getattr(controller, "starting", False)) if controller is not None else False

    def _toggle(self, bar) -> None:
        try:
            bar.toggle_executor()
        except Exception:
            logger.exception("Run bar toggle failed")
            self._pending = None

    def _on_executor_paused(self, paused=False) -> None:
        if self._disposed or self._pending != _PENDING_START:
            return
        if not paused:
            self._settle(True)

    def _on_starting_emulator(self, done=False, error=None, seconds_left=0) -> None:
        if self._disposed or not done or self._pending is None:
            return
        if error:
            # The framework already shows launch errors; don't add a second toast.
            self._pending = None
            return
        self._settle(not self._is_paused())

    # -- notifications --------------------------------------------------------

    def _settle(self, running: bool) -> None:
        self._pending = None
        self._announce(running)

    def _announce(self, running: bool) -> None:
        message = self._translate("已开启", "On") if running else self._translate("已关闭", "Off")
        try:
            self._notify_system(self._title, message)
        except Exception:
            logger.exception("Could not show the ok-spa run state notification")

    def _is_paused(self) -> bool:
        executor = self._executor()
        return True if executor is None else bool(getattr(executor, "paused", True))


def install_run_toggle_notifications(window) -> RunToggleNotifier | None:
    """Route ``window``'s Start/Stop hotkey through a :class:`RunToggleNotifier`.

    Safe to call for every window: a replacement window (e.g. after a language
    change) gets its own notifier, and the previous one is disconnected when the
    old window is disposed or destroyed.
    """
    run_bar = getattr(window, "run_bar", None)
    manager = getattr(window, "notification_manager", None)
    if run_bar is None or manager is None:
        return None
    existing = run_state_notifier_for(run_bar)
    if existing is not None:
        return existing
    notifier = RunToggleNotifier(
        run_bar,
        manager.notify_system,
        title=getattr(manager, "app_name", None) or "ok-spa",
    )
    if not notifier.install():
        notifier.deleteLater()
        return None
    set_run_state_notifier(run_bar, notifier)
    return notifier
