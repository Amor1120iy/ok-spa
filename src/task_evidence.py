"""Declared evidence levels and the fail-closed gate for daily actions.

An evidence level describes what has actually been verified for a step on the
current client.  It is deliberately conservative: an offline test is not a
real-game verification, and a partial real-game observation is not an
end-to-end result.  Mutating actions are only allowed automatically for
``live_partial`` and ``live_verified`` steps.  ``offline_verified`` steps need
an explicit opt-in, while blocked and unregistered steps are always refused.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class EvidenceLevel(str, Enum):
    OFFLINE_VERIFIED = "offline_verified"
    LIVE_PARTIAL = "live_partial"
    LIVE_VERIFIED = "live_verified"
    BLOCKED = "blocked"
    UNREGISTERED = "unregistered"


@dataclass(frozen=True)
class EvidenceSpec:
    level: EvidenceLevel
    zh_label: str
    en_label: str
    zh_detail: str
    en_detail: str
    source: str = ""


ALLOW_OFFLINE_ACTIONS_KEY = "Allow Offline-Verified Actions"

# These levels are accepted as sufficient evidence for automatic input.
AUTO_EVIDENCE = frozenset({EvidenceLevel.LIVE_PARTIAL, EvidenceLevel.LIVE_VERIFIED})
# The only lower level a user may explicitly opt in to run.
OPT_IN_EVIDENCE = frozenset({EvidenceLevel.OFFLINE_VERIFIED})


LIVE_PARTIAL_DETAIL_ZH = (
    "已有真机画面或运行基础，但尚未登记当前客户端完整链路的端到端回归结果。"
    "原有的领取守卫和确认逻辑继续生效。"
)
LIVE_PARTIAL_DETAIL_EN = (
    "Real-client screens or runtime foundations exist, but a complete end-to-end "
    "regression on the current client is not recorded. Existing claim guards and "
    "confirmation logic still apply."
)

_LIVE_PARTIAL_ESTATE = EvidenceSpec(
    EvidenceLevel.LIVE_PARTIAL,
    "真机部分验证", "Live partial",
    "保留城市地产的真机运行基础、只读预览、读数核对与领取守卫，但未登记当前客户端的完整端到端回归。",
    "City Estate keeps its real-client runtime foundation, read-only preview, "
    "balance checks and claim guard, but no complete current-client end-to-end "
    "regression is recorded.",
    "docs/estate.md; docs/faq.md",
)
_LIVE_PARTIAL_REWARD = EvidenceSpec(
    EvidenceLevel.LIVE_PARTIAL,
    "真机部分验证", "Live partial",
    "已有真机页面样本、模板校准与脱机保护流程，但未登记当前客户端完整领奖链路的端到端回归。",
    "Real-client page samples, template calibration and offline guard flows exist, "
    "but a complete current-client claim regression is not recorded.",
    "docs/daily.md; docs/faq.md",
)
_OFFLINE_ONLY = EvidenceSpec(
    EvidenceLevel.OFFLINE_VERIFIED,
    "仅离线验证", "Offline verified",
    "目前只有脱机识别、模拟画面与流程测试证据；当前客户端尚未完成端到端真机验证。",
    "Only offline recognition, synthetic-frame and flow-test evidence is recorded; "
    "current-client end-to-end real-game verification is not complete.",
    "docs/daily.md; docs/faq.md",
)
_MAIL_ACTION_OFFLINE = EvidenceSpec(
    EvidenceLevel.OFFLINE_VERIFIED,
    "仅离线验证", "Offline verified",
    "邮件的 Esc 菜单入口与「已领完」识别已在当前客户端核对；实际领取动作只有脱机识别与流程测试，"
    "因此整个步骤按最弱的领取动作计为仅离线验证，需要显式授权。",
    "The Esc-menu mail entry and the already-claimed state were checked on the "
    "current client; the actual claim action has only offline recognition and flow "
    "tests. The step is therefore classified by its weakest action as offline verified "
    "and needs explicit opt-in.",
    "docs/daily.md; docs/faq.md",
)

# Only daily steps are registered here.  Unknown ids fail closed rather than
# inheriting a reassuring default.
_EVIDENCE_BY_STEP: dict[str, EvidenceSpec] = {
    "estate": _LIVE_PARTIAL_ESTATE,
    "roam": _LIVE_PARTIAL_REWARD,
    "pass": _LIVE_PARTIAL_REWARD,
    "plan": _LIVE_PARTIAL_REWARD,
    "signin": _OFFLINE_ONLY,
    "mail": _MAIL_ACTION_OFFLINE,
    "training": _OFFLINE_ONLY,
}


def _unregistered(step_id: str) -> EvidenceSpec:
    return EvidenceSpec(
        EvidenceLevel.UNREGISTERED, "未登记证据", "Unregistered evidence",
        f"步骤 {step_id} 尚未登记证据等级；为避免未经核验的操作，自动输入被拒绝。",
        f"Step {step_id} has no declared evidence level; automatic input is refused.",
        "src/task_evidence.py",
    )


def _blocked(step_id: str) -> EvidenceSpec:
    return EvidenceSpec(
        EvidenceLevel.BLOCKED, "受阻", "Blocked",
        f"步骤 {step_id} 当前标记为受阻；解除原因前自动输入被拒绝。",
        f"Step {step_id} is currently marked blocked; automatic input is refused "
        "until the issue is cleared.",
        "src/task_evidence.py",
    )


def evidence_for_step(step_id: str) -> EvidenceSpec:
    """Return the declared evidence; unknown and blocked steps never auto-run."""
    if step_id == "blocked":
        return _blocked(step_id)
    spec = _EVIDENCE_BY_STEP.get(step_id)
    return spec if spec is not None else _unregistered(step_id)


def evidence_label(step_id: str) -> tuple[str, str]:
    """Short label pair for UI display: (Simplified Chinese, English)."""
    spec = evidence_for_step(step_id)
    return spec.zh_label, spec.en_label


def evidence_detail(step_id: str) -> tuple[str, str]:
    """Long explanation pair for tooltips and detail panels."""
    spec = evidence_for_step(step_id)
    return spec.zh_detail, spec.en_detail


def evidence_value(step_id: str) -> str:
    return evidence_for_step(step_id).level.value


def can_take_actions(step_id: str, *, allow_offline: bool = False) -> bool:
    """Whether automatic input may start for this step."""
    spec = evidence_for_step(step_id)
    if spec.level in AUTO_EVIDENCE:
        return True
    return bool(allow_offline and spec.level in OPT_IN_EVIDENCE)


def evidence_gate_reason(step_id: str, *, allow_offline: bool = False) -> str | None:
    """Return a human-readable refusal for the gate, or ``None`` when allowed."""
    if can_take_actions(step_id, allow_offline=allow_offline):
        return None
    spec = evidence_for_step(step_id)
    level = spec.level.value
    if spec.level in OPT_IN_EVIDENCE:
        return (
            f"Evidence gate: {step_id} is {level} (offline only). Automatic actions "
            f"need end-to-end live-client verification or the explicit opt-in "
            f"'{ALLOW_OFFLINE_ACTIONS_KEY}'. No input was sent."
        )
    if spec.level == EvidenceLevel.UNREGISTERED:
        return (
            f"Evidence gate: {step_id} has no registered evidence level; automatic "
            "input is refused. No input was sent."
        )
    return (
        f"Evidence gate: {step_id} is {level}; automatic input is refused until "
        "the block is cleared. No input was sent."
    )


def evidence_by_step(step_ids) -> dict[str, str]:
    """JSON-safe evidence map for a list of daily step ids."""
    return {str(step_id): evidence_value(str(step_id)) for step_id in step_ids}


def worst_evidence(step_ids) -> str:
    """Return the least-assured declared level for a group of steps."""
    order = {
        EvidenceLevel.LIVE_VERIFIED: 4,
        EvidenceLevel.LIVE_PARTIAL: 3,
        EvidenceLevel.OFFLINE_VERIFIED: 2,
        EvidenceLevel.UNREGISTERED: 1,
        EvidenceLevel.BLOCKED: 0,
    }
    values = [evidence_for_step(str(step_id)).level for step_id in step_ids]
    if not values:
        return EvidenceLevel.UNREGISTERED.value
    return min(values, key=lambda level: order[level]).value
