from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class PermissionMode(str, Enum):
    SAFE = "SAFE"
    ASSIST = "ASSIST"
    CONTROL = "CONTROL"
    ADMIN = "ADMIN"

    @classmethod
    def from_value(cls, value: str | "PermissionMode") -> "PermissionMode":
        if isinstance(value, PermissionMode):
            return value
        return cls[str(value).upper()]


class RiskLevel(str, Enum):
    READ_ONLY = "READ_ONLY"
    LOW_RISK = "LOW_RISK"
    MEDIUM_RISK = "MEDIUM_RISK"
    HIGH_RISK = "HIGH_RISK"
    CRITICAL_RISK = "CRITICAL_RISK"
    BLOCKED = "BLOCKED"

    @classmethod
    def from_value(cls, value: str | "RiskLevel") -> "RiskLevel":
        if isinstance(value, RiskLevel):
            return value
        return cls[str(value).upper()]


MODE_RANK: dict[PermissionMode, int] = {
    PermissionMode.SAFE: 0,
    PermissionMode.ASSIST: 1,
    PermissionMode.CONTROL: 2,
    PermissionMode.ADMIN: 3,
}


@dataclass(frozen=True)
class PermissionDecision:
    allowed: bool
    requires_confirmation: bool
    reason: str
    required_mode: PermissionMode
    required_confirmation: str | None = None


def required_mode_for_risk(risk: RiskLevel) -> PermissionMode:
    if risk == RiskLevel.READ_ONLY:
        return PermissionMode.SAFE
    if risk == RiskLevel.LOW_RISK:
        return PermissionMode.ASSIST
    if risk in {RiskLevel.MEDIUM_RISK, RiskLevel.HIGH_RISK}:
        return PermissionMode.CONTROL
    return PermissionMode.ADMIN


def confirmation_for_risk(risk: RiskLevel) -> str | None:
    if risk == RiskLevel.MEDIUM_RISK:
        return "voice"
    if risk == RiskLevel.HIGH_RISK:
        return "popup"
    if risk == RiskLevel.CRITICAL_RISK:
        return "typed"
    return None


def mode_at_least(current: PermissionMode, required: PermissionMode) -> bool:
    return MODE_RANK[current] >= MODE_RANK[required]


def strongest_mode(*modes: PermissionMode) -> PermissionMode:
    return max(modes, key=lambda item: MODE_RANK[item])


def confirmation_satisfies(required: str | None, provided: str | None, confirmed: bool) -> bool:
    if required is None:
        return True
    if not confirmed:
        return False
    if required == "voice":
        return provided in {"voice", "popup", "typed", None}
    if required == "popup":
        return provided in {"popup", "typed"}
    if required == "typed":
        return provided == "typed"
    return False


def evaluate_permission(
    current_mode: PermissionMode,
    tool_required_mode: PermissionMode,
    risk: RiskLevel,
    confirmed: bool = False,
    confirmation_kind: str | None = None,
) -> PermissionDecision:
    if risk == RiskLevel.BLOCKED:
        return PermissionDecision(
            allowed=False,
            requires_confirmation=False,
            reason="Action is permanently blocked by the safety policy.",
            required_mode=PermissionMode.ADMIN,
        )

    risk_mode = required_mode_for_risk(risk)
    required_mode = strongest_mode(tool_required_mode, risk_mode)
    if not mode_at_least(current_mode, required_mode):
        return PermissionDecision(
            allowed=False,
            requires_confirmation=False,
            reason=f"Requires {required_mode.value} mode; current mode is {current_mode.value}.",
            required_mode=required_mode,
        )

    required_confirmation = confirmation_for_risk(risk)
    if not confirmation_satisfies(required_confirmation, confirmation_kind, confirmed):
        return PermissionDecision(
            allowed=False,
            requires_confirmation=True,
            reason=f"Requires {required_confirmation} confirmation.",
            required_mode=required_mode,
            required_confirmation=required_confirmation,
        )

    return PermissionDecision(
        allowed=True,
        requires_confirmation=False,
        reason="Allowed.",
        required_mode=required_mode,
        required_confirmation=required_confirmation,
    )
