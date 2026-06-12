from __future__ import annotations

from typing import Any

from jarvis.backend.action_firewall import ActionFirewall
from jarvis.backend.action_types import ActionResult, ActionStatus
from jarvis.backend.permissions import RiskLevel
from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.backend.trust_rules import TrustRulesStore


class AutopilotService:
    def __init__(self, trust_rules: TrustRulesStore, firewall: ActionFirewall) -> None:
        self.trust_rules = trust_rules
        self.firewall = firewall
        self.broker: Any | None = None

    def bind_broker(self, broker: Any) -> None:
        self.broker = broker

    def status(self) -> dict[str, Any]:
        state = self.trust_rules.snapshot()
        return {
            "enabled": state["autopilot_enabled"],
            "privacy_mode": state["privacy_mode"],
            "runs_automatically": ["READ_ONLY", "LOW_RISK"],
            "trusted_only": ["MEDIUM_RISK"],
            "never_automatic": ["HIGH_RISK", "CRITICAL_RISK", "BLOCKED"],
            "uses_action_broker": True,
            "uses_action_firewall": True,
        }

    def execute(self, tool_name: str, args: dict[str, Any] | None = None, original_command: str = "") -> ActionResult:
        if self.broker is None:
            return ActionResult(
                action_id="autopilot-not-bound",
                tool_name=tool_name,
                status=ActionStatus.NOT_CONFIGURED,
                message="Autopilot is not bound to the Action Broker.",
            )
        if tool_name == "autopilot.execute":
            return ActionResult(
                action_id="autopilot-recursion-blocked",
                tool_name=tool_name,
                status=ActionStatus.BLOCKED,
                message="Autopilot cannot recursively execute itself.",
            )
        spec = self.broker.registry.get(tool_name)
        if spec is None:
            return self.broker.execute(tool_name, args=args, original_command=original_command)
        decision = self.firewall.evaluate(tool_name, spec.risk, args, autopilot=True)
        if not decision.allowed:
            status = ActionStatus.NEEDS_CONFIRMATION if decision.requires_confirmation else ActionStatus.BLOCKED
            return ActionResult(
                action_id="autopilot-firewall",
                tool_name=tool_name,
                status=status,
                message=decision.reason,
                data={"firewall": decision.to_dict(), "autopilot": True},
                requires_confirmation=decision.requires_confirmation,
                required_confirmation=decision.required_confirmation,
            )
        confirmed = spec.risk == RiskLevel.MEDIUM_RISK
        broker_args = dict(args or {})
        broker_args["__autopilot"] = True
        return self.broker.execute(
            tool_name,
            args=broker_args,
            original_command=original_command or f"autopilot {tool_name}",
            confirmed=confirmed,
            confirmation_kind="voice" if confirmed else None,
        )

    def health_check(self) -> HealthCheck:
        state = self.status()
        return HealthCheck(
            name="autopilot",
            status=FeatureStatus.PARTIAL if state["enabled"] else FeatureStatus.DISABLED,
            message="Autopilot is enabled as a brokered executor, without autonomous scheduling." if state["enabled"] else "Autopilot is implemented but disabled.",
            details=state,
        )
