from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from jarvis.backend.permissions import RiskLevel
from jarvis.backend.safety import SensitivityLevel, detect_sensitive_content
from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.backend.trust_rules import TrustRulesStore


@dataclass(frozen=True)
class FirewallDecision:
    allowed: bool
    reason: str
    policy: str
    requires_confirmation: bool = False
    required_confirmation: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "policy": self.policy,
            "requires_confirmation": self.requires_confirmation,
            "required_confirmation": self.required_confirmation,
            "details": self.details,
        }


class ActionFirewall:
    HARD_BLOCKED_PREFIXES = (
        "credentials.steal",
        "security.disable",
        "shell.hidden_persistence",
    )
    SENSITIVE_SEND_TOOLS = {
        "android.send_text",
        "android.send_file",
        "android.ntfy_send",
        "android.kdeconnect_share",
    }

    def __init__(self, trust_rules: TrustRulesStore) -> None:
        self.trust_rules = trust_rules

    def evaluate(
        self,
        tool_name: str,
        risk: RiskLevel,
        args: dict[str, Any] | None = None,
        *,
        autopilot: bool = False,
        confirmed: bool = False,
        confirmation_kind: str | None = None,
    ) -> FirewallDecision:
        clean_args = args or {}
        rule = self.trust_rules.rule_for(tool_name)
        state = self.trust_rules.snapshot()

        if tool_name.startswith(self.HARD_BLOCKED_PREFIXES) or rule == "never_allow":
            return FirewallDecision(False, "Action Firewall permanently blocks this action.", "never_allow")

        if autopilot and risk in {RiskLevel.HIGH_RISK, RiskLevel.CRITICAL_RISK, RiskLevel.BLOCKED}:
            return FirewallDecision(False, "Autopilot cannot run high/critical/blocked actions.", "autopilot_risk_limit")

        sensitive = self._sensitivity(clean_args)
        if tool_name in self.SENSITIVE_SEND_TOOLS and sensitive != SensitivityLevel.NONE:
            required = "typed" if sensitive == SensitivityLevel.SEVERE_SECRET else "popup"
            confirmation_ok = confirmed and (
                confirmation_kind == "typed"
                if required == "typed"
                else confirmation_kind in {"popup", "typed"}
            )
            if not confirmation_ok:
                return FirewallDecision(
                    False,
                    "Sensitive/private content requires visible confirmation.",
                    "sensitive_content",
                    requires_confirmation=True,
                    required_confirmation=required,
                    details={"sensitivity": sensitive.value, "delivery_status": "BLOCKED_SENSITIVE"},
                )

        if (
            tool_name == "screen.screenshot_request"
            and state["privacy_mode"]
            and (not confirmed or confirmation_kind not in {"popup", "typed"})
        ):
            return FirewallDecision(
                False,
                "Privacy Mode requires visible screenshot confirmation.",
                "privacy_mode",
                requires_confirmation=True,
                required_confirmation="popup",
            )

        if rule == "always_ask" and not confirmed:
            return FirewallDecision(
                False,
                "Trust Rules require confirmation for this action.",
                "always_ask",
                requires_confirmation=True,
                required_confirmation="popup",
            )

        if autopilot:
            if not state["autopilot_enabled"]:
                return FirewallDecision(False, "Autopilot is disabled.", "autopilot_disabled")
            if risk == RiskLevel.MEDIUM_RISK and rule != "always_allow":
                return FirewallDecision(
                    False,
                    "Autopilot may run medium-risk actions only when explicitly trusted.",
                    "medium_requires_trust",
                    requires_confirmation=True,
                    required_confirmation="voice",
                )

        return FirewallDecision(
            True,
            "Action Firewall allows the action; Action Broker permissions still apply.",
            rule or "default",
            details={"sensitivity": sensitive.value},
        )

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="action_firewall",
            status=FeatureStatus.WORKING,
            message="Action Firewall evaluates Trust Rules, privacy, sensitive sends, and Autopilot risk limits.",
            details={"hard_blocked_prefixes": list(self.HARD_BLOCKED_PREFIXES)},
        )

    def _sensitivity(self, value: Any) -> SensitivityLevel:
        highest = SensitivityLevel.NONE
        for text in self._strings(value):
            finding = detect_sensitive_content(text)
            if finding.level == SensitivityLevel.SEVERE_SECRET:
                return finding.level
            if finding.level == SensitivityLevel.SENSITIVE:
                highest = finding.level
        return highest

    def _strings(self, value: Any) -> list[str]:
        if isinstance(value, str):
            return [value]
        if isinstance(value, dict):
            result: list[str] = []
            for item in value.values():
                result.extend(self._strings(item))
            return result
        if isinstance(value, (list, tuple, set)):
            result = []
            for item in value:
                result.extend(self._strings(item))
            return result
        return []
