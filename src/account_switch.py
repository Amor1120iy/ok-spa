"""Decide the next step of an optional saved-login account rotation.

The rotation never reads or types a credential.  It only acts on what the game
already shows: the saved-login list, the switch confirmation, and the UID in
the open world.  Every decision funnels through :meth:`RotationSession.step`,
which fails closed — an unrecognised screen, a captcha or agreement prompt, an
unreadable UID, a missing entry or a pending charge record all stop the
rotation before any task input is sent.

The module is pure decision logic plus the entry book; it sends no input and
touches no window, so it is fully testable offline.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.accounts import AccountEntry, AccountState, apply_account

# Screen kinds an observer can report.
SAVED_LIST = "saved_list"
CONFIRM_DIALOG = "confirm"
WORLD = "world"
CAPTCHA = "captcha"
AGREEMENT = "agreement"
UNKNOWN = "unknown"

# Decisions.
CLICK_ACCOUNT = "click_account"
CONFIRM_SWITCH = "confirm"
DONE = "done"
STOP = "stop"
#: A frame that needs no input; the switch is still waiting for the next screen.
WAIT = "wait"

# What one rotation frame means for the caller.
#: ``ACTIVE`` — a step was taken; the next frame continues the switch.
ROTATION_ACTIVE = "active"
#: ``IDLE`` — no rotation is running; normal login handling may proceed.
ROTATION_IDLE = "idle"
#: ``HALT`` — the rotation stopped; no further input may be sent this frame.
ROTATION_HALT = "halt"

PHASE_IDLE = "idle"
PHASE_CLICKED = "clicked"
PHASE_CONFIRMED = "confirmed"


@dataclass(frozen=True)
class ScreenObservation:
    """What one frame shows, as reported by an observer.

    ``accounts`` holds the visible (phone prefix, phone suffix) pairs of the
    saved-login list and ``uid`` the masked UID read from the open world.  An
    observer that cannot decide reports :data:`UNKNOWN`; it never guesses.
    """

    kind: str
    accounts: tuple[tuple[str, str], ...] = ()
    uid: str = ""
    note: str = ""


@dataclass(frozen=True)
class Decision:
    """One step: what to do next and why."""

    action: str
    reason: str = ""
    entry: AccountEntry | None = None
    applied: tuple[str, ...] = ()

    @property
    def stopped(self) -> bool:
        return self.action == STOP


def _stop(reason: str, entry: AccountEntry | None = None) -> Decision:
    return Decision(STOP, reason, entry)


class UnavailableLedger:
    """A ledger stand-in used when the real pending-charge book cannot be opened.

    Rotation must fail closed in that case, so a snapshot always raises and the
    session stops with the usual unreadable-ledger message.
    """

    def snapshot(self):
        raise RuntimeError("pending charge ledger unavailable")


class RotationSession:
    """Walk the rotation order once per observed screen.

    The session keeps no hidden fallback: when a switch fails it stops, and the
    caller must start a new run instead of continuing with the previous
    account's settings.
    """

    def __init__(self, state: AccountState, *, ledger=None):
        self.state = state
        self.ledger = ledger
        self.entries = state.order()
        self.index = 0
        self.phase = PHASE_IDLE
        self.current: AccountEntry | None = None
        #: Set once a frame showed the uID of the account the switch targets.
        self.uid_verified = False

    @property
    def target(self) -> AccountEntry | None:
        if 0 <= self.index < len(self.entries):
            return self.entries[self.index]
        return None

    def _pending_blocked(self) -> str:
        """Return a reason when the pending-charge ledger forbids a switch."""
        if self.ledger is None:
            return ""
        try:
            snapshot = self.ledger.snapshot()
        except Exception:
            return "待核扣费记录无法读取，已停止轮换"
        if getattr(snapshot, "corrupt", False):
            return "待核扣费记录已损坏，请先核对后再轮换账号"
        if getattr(snapshot, "pending", ()):
            return "存在未核对的扣费记录，轮换账号前请先在任务设置中核对归档"
        return ""

    def step(self, observation: ScreenObservation) -> Decision:
        """Return the next decision for one observed screen."""
        blocked = self._pending_blocked()
        if blocked:
            return _stop(blocked)
        if not self.state.enabled:
            return _stop("多账号轮换未启用")
        if not self.entries:
            return _stop("还没有保存任何账号")
        target = self.target
        if target is None:
            return _stop("轮换顺序已走到末尾")

        kind = observation.kind
        if kind in (CAPTCHA, AGREEMENT):
            label = "验证码" if kind == CAPTCHA else "用户协议或隐私确认"
            return _stop(f"出现{label}页面，轮换停止，请手动处理后重试", target)
        if kind == UNKNOWN:
            return _stop("无法确认当前登录界面，轮换停止", target)

        if kind == SAVED_LIST:
            visible = {(prefix, suffix) for prefix, suffix in observation.accounts}
            if not visible:
                return _stop("登录列表里没有识别到任何账号", target)
            pair = (target.phone_prefix, target.phone_suffix)
            if pair not in visible:
                return _stop(f"登录列表中没有 {target.phone} 对应的账号", target)
            if sum(1 for seen in observation.accounts if seen == pair) > 1:
                return _stop(
                    f"登录列表里有多行显示 {target.phone}，无法确定点击哪一行，已停止", target,
                )
            if self.phase == PHASE_CONFIRMED:
                return _stop("切换后登录列表再次出现，说明切换没有生效，已停止", target)
            if self.phase == PHASE_CLICKED and self.current is target:
                # The click was already sent; wait for the confirmation dialog
                # instead of clicking the same row again.
                return Decision(
                    WAIT, f"已点击 {target.phone}，等待切换确认弹窗", target,
                )
            self.phase = PHASE_CLICKED
            self.current = target
            return Decision(
                CLICK_ACCOUNT, f"点击登录列表中的 {target.phone}", target,
            )

        if kind == CONFIRM_DIALOG:
            if self.phase != PHASE_CLICKED or self.current is None:
                return _stop("出现了切换确认弹窗，但不是本次轮换触发的，已停止", target)
            if self.current.label != target.label:
                return _stop("确认弹窗对应的账号与轮换目标不一致，已停止", target)
            self.phase = PHASE_CONFIRMED
            return Decision(
                CONFIRM_SWITCH, f"确认切换到 {target.phone}", target,
            )

        if kind == WORLD:
            if self.phase != PHASE_CONFIRMED:
                return _stop("进入大世界前没有完成一次切换，已停止", target)
            observed = observation.uid.strip()
            if not observed:
                return _stop("没有读到当前 UID，无法核对账号，已停止", target)
            if observed != target.uid:
                return _stop(
                    f"当前 UID 与账号 {target.label} 记录的不一致，已停止轮换", target,
                )
            self.uid_verified = True
            return Decision(DONE, f"已切换到 {target.label}", target)

        return _stop(f"无法识别的登录界面状态：{kind}", target)

    def apply(self, config) -> Decision:
        """Load the verified account's metadata into ``config`` after ``DONE``."""
        if self.phase != PHASE_CONFIRMED or self.current is None or not self.uid_verified:
            return _stop("尚未完成 UID 核对，不能加载账号配置")
        try:
            written = apply_account(config, self.current)
        except Exception as error:  # noqa: BLE001 - report, never half-apply
            return _stop(f"账号配置加载失败：{error}")
        return Decision(
            DONE, f"已加载 {self.current.label} 的方案与培养目标", self.current, written,
        )

    def next_account(self) -> AccountEntry | None:
        """Move to the next entry in the rotation order."""
        if self.index + 1 >= len(self.entries):
            return None
        self.index += 1
        self.phase = PHASE_IDLE
        self.current = None
        self.uid_verified = False
        return self.target


def plan_steps(state: AccountState, *, ledger=None) -> tuple[AccountEntry, ...]:
    """Return the accounts a rotation would visit, or nothing when disabled."""
    if not state.enabled:
        return ()
    session = RotationSession(state, ledger=ledger)
    return tuple(entry for entry in session.entries)


#: Hard stop so a mis-read screen can never loop forever.
MAX_STEPS = 24


class RotationDriver:
    """Drive one rotation through injected screen readers and clickers.

    The driver owns no input of its own: ``observe`` returns the current
    :class:`ScreenObservation`, ``click_account`` and ``confirm`` perform the two
    actions and report whether the input was accepted.  Every failure stops the
    rotation instead of guessing, so a caller can never continue with a half
    switched account.
    """

    def __init__(
        self,
        session: RotationSession,
        *,
        observe,
        click_account,
        confirm,
        max_steps: int = MAX_STEPS,
    ):
        self.session = session
        self.observe = observe
        self.click_account = click_account
        self.confirm = confirm
        self.max_steps = max(1, int(max_steps))
        self.steps = 0
        self.decisions: list[Decision] = []
        self.last_error: Exception | None = None
        self.error = ""

    def run(self) -> Decision:
        """Run until a decision is terminal, recording every step taken."""
        last = _stop("没有观察到任何登录界面")
        while True:
            decision = self.advance()
            last = decision
            if decision.stopped or decision.action == DONE:
                return decision

    def advance(self) -> Decision:
        """Take exactly one step: observe once, act once, report the decision.

        A non-terminal action means the caller should observe the next frame
        (the login screen takes one frame per step).  Every failure returns a
        terminal stop, so a caller can never continue on a half-switched
        account.
        """
        self.steps += 1
        if self.steps > self.max_steps:
            # The cap must bite on the per-frame path too: a caller that only
            # ever calls ``advance()`` would otherwise loop forever.
            return self._finish(_stop("轮换步数超过上限，已停止"))
        try:
            observation = self.observe()
        except Exception as error:  # noqa: BLE001 - a failed read stops the run
            return self._finish(_stop(f"读取登录界面失败：{error}"))
        decision = self.session.step(observation)
        self.decisions.append(decision)
        if decision.stopped or decision.action == DONE:
            return decision
        if decision.action == CLICK_ACCOUNT:
            if not self._act(self.click_account, decision.entry):
                return self._finish(_stop("点击登录列表里的账号失败，已停止", decision.entry))
        elif decision.action == CONFIRM_SWITCH:
            if not self._act(self.confirm, decision.entry):
                return self._finish(_stop("确认切换账号失败，已停止", decision.entry))
        return decision

    def _act(self, action, entry) -> bool:
        try:
            return bool(action(entry))
        except Exception as error:  # noqa: BLE001 - reported as a stop reason
            self.last_error = error
            self.error = str(error)
            return False

    def _finish(self, decision: Decision) -> Decision:
        self.decisions.append(decision)
        return decision
