"""Hilbert Hotel automation: enter, register, and navigate to the battle door."""
from __future__ import annotations

from ok import Logger

from src.diagnostic_log import record_diagnostic
from src.hotel.adapter import HotelSession
from src.hotel.engine import HotelEngine
from src.task_control import is_task_cancel
from src.task_icons import task_icon
from src.tasks.foreground import ForegroundGuard
from src.tasks.MyBaseTask import MyBaseTask

logger = Logger.get_logger(__name__)

_DIFFICULTY_MODES = {
    "Lowest": "lowest",
    "Highest": "highest",
    "One Below Highest": "highest_minus_1",
}


class AutoHotelTask(ForegroundGuard, MyBaseTask):
    """One foreground-only Hilbert Hotel session up to the battle entrance."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.icon = task_icon("hotel")
        self.name = "Hilbert Hotel"
        self.description = (
            "Automates the free-flow part of Hilbert Hotel (Simplified Chinese UI, "
            "16:9 at 1920x1080 reference): enter from the in-game main menu with "
            "城中大事 visible, choose the requested difficulty, register, locate "
            "each room door, and walk up to the battle entrance. Stops and saves a "
            "screenshot whenever the difficulty is unclear, a special selection "
            "appears, the room number conflicts, or a battle is about to start. It "
            "does not fight battles, claim rewards, buy items, or buy stamina."
        )
        self.default_config.update({
            "Difficulty": "Lowest",
            "Tier Offset": 1,
        })
        self.config_description.update({
            "Difficulty": (
                "Requested difficulty tier: Lowest = first unlocked tier; Highest = "
                "highest unlocked tier; One Below Highest = highest unlocked tier "
                "minus Tier Offset."
            ),
            "Tier Offset": (
                "How many tiers below the highest unlocked tier to choose when "
                "Difficulty is One Below Highest (1-4). Ignored for other modes."
            ),
        })
        self.config_type.update({
            "Difficulty": {
                "options": list(_DIFFICULTY_MODES),
            },
        })

    def validate_config(self, key, value):
        if key == "Difficulty":
            if value not in _DIFFICULTY_MODES:
                return "Difficulty must be Lowest, Highest, or One Below Highest."
        elif key == "Tier Offset":
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 4:
                return "Tier Offset must be an integer from 1 to 4."
        return None

    def run(self):
        difficulty = self.config.get("Difficulty", "Lowest")
        offset = self.config.get("Tier Offset", 1)
        error = self.validate_config("Difficulty", difficulty)
        if error is None:
            error = self.validate_config("Tier Offset", offset)
        if error:
            self.info_set("Task Result", error)
            self.log_warning(error, notify=True)
            record_diagnostic(self, "task_outcome", outcome="invalid_config", result=False, error=error)
            self.capture_failure(error, code="invalid_config")
            return False
        mode = _DIFFICULTY_MODES[difficulty]
        session = HotelSession(self)
        try:
            result = HotelEngine(session, mode=mode, offset=offset).run()
        except Exception as exc:
            if is_task_cancel(exc):
                raise
            logger.exception(exc)
            message = (
                f"Hilbert Hotel stopped after {type(exc).__name__}; "
                "check the game screen before retrying."
            )
            self.info_set("Task Result", message)
            self.log_warning(message, notify=True)
            record_diagnostic(
                self, "task_outcome", outcome="unexpected_error", result=False,
                mode=mode, offset=offset, error_type=type(exc).__name__, error=str(exc),
            )
            self.capture_failure(
                message, code="unexpected_error", error=f"{type(exc).__name__}: {exc}"
            )
            return False
        finally:
            close_session = getattr(session, "close", None)
            if callable(close_session):
                close_session()
        message = result.message
        self.info_set("Task Result", message)
        if result.ok:
            self.log_info(message, notify=True)
            record_diagnostic(
                self, "task_outcome", outcome="finished", result=True,
                mode=mode, offset=offset, rooms=list(result.rooms), actions=result.actions,
            )
        else:
            self.log_warning(message, notify=True)
            record_diagnostic(
                self, "task_outcome", outcome="stopped", result=False,
                mode=mode, offset=offset, rooms=list(result.rooms), actions=result.actions,
            )
            self.capture_failure(message, code="hotel_stopped")
        return result.ok
