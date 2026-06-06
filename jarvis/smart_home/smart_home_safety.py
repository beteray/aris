from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from jarvis.backend.permissions import RiskLevel
from jarvis.smart_home.entity_registry import SmartHomeEntity


@dataclass(frozen=True)
class SmartHomeSafetyDecision:
    allowed: bool
    risk: RiskLevel
    reason: str
    requires_confirmation: bool
    required_confirmation: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "risk": self.risk.value,
            "reason": self.reason,
            "requires_confirmation": self.requires_confirmation,
            "required_confirmation": self.required_confirmation,
        }


class SmartHomeSafety:
    READ_ONLY_DOMAINS = {"sensor", "binary_sensor"}
    LOW_DOMAINS = {"light", "scene", "media_player"}
    MEDIUM_DOMAINS = {"switch", "fan", "cover", "climate", "automation"}
    HIGH_DOMAINS = {"lock", "alarm_control_panel", "camera"}

    def evaluate(
        self,
        action: str,
        entity: SmartHomeEntity | None,
        config: dict[str, Any],
        *,
        privacy_mode: bool,
        confirmed: bool = False,
        confirmation_kind: str | None = None,
    ) -> SmartHomeSafetyDecision:
        domain = entity.domain if entity is not None else action.split("_")[-1]
        read_only = action.startswith(("get_", "read_", "check_", "list_"))
        if read_only and domain not in {"camera"}:
            if privacy_mode and domain in {"binary_sensor", "lock", "alarm_control_panel"}:
                return self._confirm(RiskLevel.MEDIUM_RISK, "Privacy Mode protects presence-sensitive sensor status.", confirmed, confirmation_kind)
            return SmartHomeSafetyDecision(True, RiskLevel.READ_ONLY, "Read-only smart home action allowed.", False, None)

        if domain == "camera":
            if privacy_mode or not bool(config.get("camera_access_enabled")):
                return SmartHomeSafetyDecision(False, RiskLevel.HIGH_RISK, "Camera access is disabled or blocked by Privacy Mode.", False, None)
            return self._confirm(RiskLevel.HIGH_RISK, "Camera access requires high-risk confirmation.", confirmed, confirmation_kind)
        if domain == "lock":
            if not bool(config.get("lock_control_enabled")):
                return SmartHomeSafetyDecision(False, RiskLevel.HIGH_RISK, "Lock control is disabled.", False, None)
            return self._confirm(RiskLevel.HIGH_RISK, "Lock control requires high-risk confirmation.", confirmed, confirmation_kind)
        if domain == "alarm_control_panel":
            if not bool(config.get("alarm_control_enabled")):
                return SmartHomeSafetyDecision(False, RiskLevel.HIGH_RISK, "Alarm control is disabled.", False, None)
            return self._confirm(RiskLevel.HIGH_RISK, "Alarm control requires high-risk confirmation.", confirmed, confirmation_kind)
        if entity is not None and entity.high_power and action.startswith(("turn_on", "toggle")):
            if not bool(config.get("high_power_plug_control_enabled")):
                return SmartHomeSafetyDecision(False, RiskLevel.HIGH_RISK, "High-power plug control is disabled.", False, None)
            return self._confirm(RiskLevel.HIGH_RISK, "High-power plug control requires confirmation.", confirmed, confirmation_kind)
        if domain in self.MEDIUM_DOMAINS:
            return self._confirm(RiskLevel.MEDIUM_RISK, "Medium-risk smart home action requires confirmation.", confirmed, confirmation_kind)
        return SmartHomeSafetyDecision(True, RiskLevel.LOW_RISK, "Low-risk smart home action allowed.", False, None)

    def _confirm(
        self,
        risk: RiskLevel,
        reason: str,
        confirmed: bool,
        confirmation_kind: str | None,
    ) -> SmartHomeSafetyDecision:
        required = "popup" if risk == RiskLevel.HIGH_RISK else "voice"
        kinds = {"popup", "typed"} if required == "popup" else {"voice", "popup", "typed", None}
        allowed = confirmed and confirmation_kind in kinds
        return SmartHomeSafetyDecision(allowed, risk, reason, not allowed, required if not allowed else None)
