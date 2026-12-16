import time

from ok import Logger, communicate
from src.battle_vision import find_combat_hud, find_locked_marker, find_pending_marker
from src.combat_input import combat_input
from src.tasks.GameTriggerTask import GameTriggerTask
from src.tasks.foreground import ForegroundGuard

logger = Logger.get_logger(__name__)


class AutoBattleTask(ForegroundGuard, GameTriggerTask):
    """Trigger task: hold left click for simplified combat on a locked target.

    With Auto Lock off, only a locked reticle starts and sustains the held
    attack.  With Auto Lock on, a pending-target icon first triggers the lock
    button, and the held attack starts after the locked reticle is confirmed.
    The in-game simplified combat handles combos, so no movement keys are sent.
    Dodge and resolve responses briefly interrupt the hold and chain it back;
    after that the hold survives short reticle dropouts while combos or prompt
    animations are playing.  Both holding and automatic locking require the
    fixed simplified-combat HUD to be visible, so a reticle-like bright shape
    in exploration or story scenes cannot start an attack.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "Auto Battle"
        self.description = (
            "For in-game simplified combat: hold the left mouse button after a target is locked. "
            "With Auto Lock off, lock a target manually; with it on, press the lock button when "
            "a lockable target is detected, then attack once the lock is confirmed. Keep Auto "
            "Resolve and Auto Dodge enabled for prompt responses."
        )
        self.trigger_branch = "Combat Assist"
        self.trigger_interval = 0.12
        self._holding_attack = False
        self._last_reticle_at = -1e9
        self._last_lock_at = -1e9
        self.default_config.update({
            "_enabled": True,
            "Auto Lock": False,
            "Lock Button": "middle",
            "Lock Threshold": 0.72,
            "Pending Threshold": 0.60,
            "Lock Cooldown (s)": 2.0,
            "Lock Loss Grace (s)": 1.5,
        })
        self.config_description.update({
            "Auto Lock": "Automatically press Lock Button when a lockable target is detected. Off: attack only after you lock a target manually.",
            "Lock Button": "Mouse button used once to lock a newly found target (left/middle/right).",
            "Lock Threshold": "White-reticle shape score needed to confirm a lock (0.3-0.99; default 0.72).",
            "Pending Threshold": "Tiny pending-target icon score needed to try the lock key (0.3-0.99; default 0.60).",
            "Lock Cooldown (s)": "Seconds before retrying the lock key while the pending-target icon stays visible.",
            "Lock Loss Grace (s)": "Seconds to keep holding left when the locked reticle briefly disappears during combos or prompt animations (0-10; default 1.5).",
        })

    def on_create(self):
        super().on_create()
        combat_input.bind_attacker(self)
        communicate.executor_paused.connect(self._on_executor_paused)

    def on_destroy(self):
        self._release_inputs()
        combat_input.unbind_attacker(self)
        try:
            communicate.executor_paused.disconnect(self._on_executor_paused)
        except Exception:
            pass
        super().on_destroy()

    def disable(self):
        self._release_inputs()
        super().disable()

    def _on_executor_paused(self, paused=False):
        if paused:
            self._release_inputs()

    def validate_config(self, key, value):
        if key == "Auto Lock":
            if not isinstance(value, bool):
                return "Auto Lock must be true or false."
            return None
        if key in ("Lock Threshold", "Pending Threshold"):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0.30 <= value <= 0.99:
                return f"{key} must be a number between 0.30 and 0.99."
            return None
        if key == "Lock Cooldown (s)":
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 60:
                return "Lock Cooldown must be between 0 and 60 seconds."
            return None
        if key == "Lock Loss Grace (s)":
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 10:
                return "Lock Loss Grace must be between 0 and 10 seconds."
            return None
        if key == "Lock Button":
            if not isinstance(value, str) or value.strip().lower() not in ("left", "middle", "right"):
                return "Lock Button must be left, middle or right."
            return None
        return None

    def _release_inputs(self):
        self._release_attack()

    def _release_attack(self):
        if self._holding_attack:
            try:
                self.mouse_up(key="left")
            except Exception:
                logger.exception("failed to release attack button")
            finally:
                self._holding_attack = False

    def _hold_attack(self):
        if not self._holding_attack:
            self.mouse_down(key="left")
            self._holding_attack = True

    def suspend_attack_for_prompt(self):
        """Called by the coordinator right before a dodge / resolve action."""
        if not self._holding_attack:
            return False
        self._release_attack()
        return True

    def resume_attack_after_prompt(self):
        """Press and hold left again as soon as the prompt action finishes."""
        if combat_input.is_prompt_response_active() or not self.enabled or not self._is_foreground():
            self._release_attack()
            return False
        frame = getattr(self, "frame", None)
        if frame is None or find_combat_hud(frame) is None:
            self._release_attack()
            return False
        self._hold_attack()
        if self._holding_attack:
            # Give the reticle a fresh grace window: it is often hidden while
            # the dodge / resolve animation is finishing.
            self._last_reticle_at = time.monotonic()
            self.info_set("State", "Attacking")
        return self._holding_attack

    def run(self):
        if not self._is_foreground():
            self._release_inputs()
            self.info_set("State", "Waiting for Game")
            return False
        if combat_input.is_prompt_response_active():
            # A dodge / resolve action is using the mouse or Shift.  Do not
            # fight it by re-pressing left during the response itself.
            self._release_inputs()
            return False

        frame = getattr(self, "frame", None)
        if frame is None:
            self._release_attack()
            self.info_set("State", "Waiting for Lock")
            return False
        # A locked-reticle template score alone is not proof of combat: a
        # bright object or HUD fragment while walking can resemble the white
        # reticle.  Fail closed unless the fixed simplified-combat HUD is
        # visible.  This also cancels an existing hold immediately, before
        # the reticle-loss grace window or automatic lock is considered.
        if find_combat_hud(frame) is None:
            self._release_attack()
            self.info_set("State", "Waiting for Combat HUD")
            return False

        config = self.config
        now = time.monotonic()
        locked = find_locked_marker(
            frame,
            threshold=float(config.get("Lock Threshold", 0.72)),
        )
        if locked is not None:
            self._last_reticle_at = now
            self._hold_attack()
            self.info_set("State", "Attacking")
            self.info_set("Target", f"{locked.center_x:.2f}, {locked.center_y:.2f}")
            return True

        # The reticle can vanish for a few frames during simplified-combat
        # animations and right after a dodge / resolve response.  Keep the
        # existing hold through that grace window instead of releasing and
        # turning the combo into a lone click.
        grace = float(config.get("Lock Loss Grace (s)", 1.5))
        if self._holding_attack and now - self._last_reticle_at < grace:
            self.info_set("State", "Attacking")
            return True

        # A sustained loss of the reticle means the target was unlocked or
        # died: release so the next lock starts cleanup / attacks cleanly.
        self._release_attack()
        if not bool(config.get("Auto Lock", False)):
            self.info_set("State", "Waiting for Lock")
            return False

        pending = find_pending_marker(
            frame,
            threshold=float(config.get("Pending Threshold", 0.60)),
        )
        if pending is None:
            self.info_set("State", "Waiting for Lock")
            return False
        self.info_set("Target", f"{pending.center_x:.2f}, {pending.center_y:.2f}")
        self.info_set("State", "Locking Target")
        if now - self._last_lock_at < float(config.get("Lock Cooldown (s)", 2.0)):
            return False
        if not self._is_foreground():
            self._release_inputs()
            return False
        button = str(config.get("Lock Button", "middle")).strip().lower()
        self.click(key=button, down_time=0.03, after_sleep=0)
        self._last_lock_at = time.monotonic()
        logger.info(
            f"Pending target at {pending.center_x:.3f},{pending.center_y:.3f}; pressed {button} to lock"
        )
        return True
