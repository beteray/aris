from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from jarvis.backend.action_feedback import with_action_feedback
from jarvis.backend.action_firewall import ActionFirewall
from jarvis.backend.action_types import ActionResult, ActionStatus
from jarvis.backend.logger import JsonlLogger
from jarvis.backend.permissions import (
    PermissionMode,
    RiskLevel,
    confirmation_for_risk,
    evaluate_permission,
)
from jarvis.backend.tool_registry import ToolContext, ToolRegistry


@dataclass
class BrokerState:
    mode: PermissionMode
    emergency_stop_active: bool = False


class ActionBroker:
    def __init__(
        self,
        registry: ToolRegistry,
        context: ToolContext,
        logger: JsonlLogger,
        default_mode: PermissionMode = PermissionMode.SAFE,
        undo_manager: Any | None = None,
        action_firewall: ActionFirewall | None = None,
    ) -> None:
        self.registry = registry
        self.context = context
        self.logger = logger
        self.state = BrokerState(mode=default_mode)
        self.undo_manager = undo_manager
        self.action_firewall = action_firewall

    def set_mode(self, mode: PermissionMode | str) -> None:
        self.state.mode = PermissionMode.from_value(mode)
        self.logger.action({"event": "mode_changed", "mode": self.state.mode.value})

    def trigger_emergency_stop(self, source: str = "manual") -> ActionResult:
        self.state.emergency_stop_active = True
        self.state.mode = PermissionMode.SAFE
        result = ActionResult(
            action_id=str(uuid.uuid4()),
            tool_name="emergency.stop",
            status=ActionStatus.STOPPED,
            message="Emergency stop active. Mode returned to SAFE.",
            data={"source": source, "mode": self.state.mode.value},
            verification={"logged": True, "mode": self.state.mode.value},
        )
        result = with_action_feedback(result)
        self.logger.action({"event": "emergency_stop", "source": source, "result": result.to_dict()})
        return result

    def clear_emergency_stop(self) -> None:
        self.state.emergency_stop_active = False
        self.logger.action({"event": "emergency_stop_cleared"})

    def execute(
        self,
        tool_name: str,
        args: dict[str, Any] | None = None,
        original_command: str = "",
        confirmed: bool = False,
        confirmation_kind: str | None = None,
    ) -> ActionResult:
        action_id = str(uuid.uuid4())
        clean_args = args or {}
        tool = self.registry.get(tool_name)
        if tool is None:
            result = ActionResult(
                action_id=action_id,
                tool_name=tool_name,
                status=ActionStatus.NOT_FOUND,
                message=f"Tool not found: {tool_name}",
            )
            result = with_action_feedback(result)
            self._log_result(result, clean_args, original_command)
            return result

        if self.state.emergency_stop_active and tool.risk != RiskLevel.READ_ONLY:
            result = ActionResult(
                action_id=action_id,
                tool_name=tool_name,
                status=ActionStatus.BLOCKED,
                message="Emergency stop is active. Non-read-only actions are blocked.",
                data={"mode": self.state.mode.value},
            )
            result = with_action_feedback(result)
            self._log_result(
                result,
                clean_args,
                original_command,
                tool_risk=tool.risk,
                tool_required_mode=tool.required_mode,
                confirmed=confirmed,
                confirmation_kind=confirmation_kind,
            )
            return result

        if not tool.enabled:
            result = ActionResult(
                action_id=action_id,
                tool_name=tool_name,
                status=ActionStatus.NOT_CONFIGURED,
                message=f"Tool is disabled: {tool_name}",
            )
            result = with_action_feedback(result)
            self._log_result(
                result,
                clean_args,
                original_command,
                tool_risk=tool.risk,
                tool_required_mode=tool.required_mode,
                confirmed=confirmed,
                confirmation_kind=confirmation_kind,
            )
            return result

        decision = evaluate_permission(
            current_mode=self.state.mode,
            tool_required_mode=tool.required_mode,
            risk=tool.risk,
            confirmed=confirmed,
            confirmation_kind=confirmation_kind,
        )
        if not decision.allowed:
            status = ActionStatus.NEEDS_CONFIRMATION if decision.requires_confirmation else ActionStatus.BLOCKED
            result = ActionResult(
                action_id=action_id,
                tool_name=tool_name,
                status=status,
                message=decision.reason,
                requires_confirmation=decision.requires_confirmation,
                required_confirmation=decision.required_confirmation,
                data={"required_mode": decision.required_mode.value, "current_mode": self.state.mode.value},
            )
            result = with_action_feedback(result)
            self._log_result(
                result,
                clean_args,
                original_command,
                tool_risk=tool.risk,
                tool_required_mode=tool.required_mode,
                confirmed=confirmed,
                confirmation_kind=confirmation_kind,
            )
            return result

        if self.action_firewall is not None:
            firewall_decision = self.action_firewall.evaluate(
                tool_name,
                tool.risk,
                clean_args,
                confirmed=confirmed,
                confirmation_kind=confirmation_kind,
            )
            if not firewall_decision.allowed:
                status = (
                    ActionStatus.NEEDS_CONFIRMATION
                    if firewall_decision.requires_confirmation
                    else ActionStatus.BLOCKED
                )
                result = ActionResult(
                    action_id=action_id,
                    tool_name=tool_name,
                    status=status,
                    message=firewall_decision.reason,
                    data={
                        "firewall": firewall_decision.to_dict(),
                        "mode": self.state.mode.value,
                        **firewall_decision.details,
                    },
                    requires_confirmation=firewall_decision.requires_confirmation,
                    required_confirmation=firewall_decision.required_confirmation,
                )
                result = with_action_feedback(result)
                self._log_result(
                    result,
                    clean_args,
                    original_command,
                    tool_risk=tool.risk,
                    tool_required_mode=tool.required_mode,
                    confirmed=confirmed,
                    confirmation_kind=confirmation_kind,
                )
                return result

        try:
            handler_args = {
                **clean_args,
                "__confirmed": confirmed,
                "__confirmation_kind": confirmation_kind,
            }
            execution = tool.handler(handler_args, self.context)
            result = ActionResult(
                action_id=action_id,
                tool_name=tool_name,
                status=execution.status,
                message=execution.message,
                data=execution.data,
                verification=execution.verification,
                reversible=execution.reversible,
                requires_confirmation=execution.requires_confirmation,
                required_confirmation=execution.required_confirmation,
            )
            result = with_action_feedback(result)
        except Exception as exc:
            result = ActionResult(
                action_id=action_id,
                tool_name=tool_name,
                status=ActionStatus.ERROR,
                message=str(exc),
            )
            result = with_action_feedback(result)
            self.logger.error({"event": "tool_exception", "tool_name": tool_name, "error": str(exc)})

        self._log_result(
            result,
            clean_args,
            original_command,
            tool_risk=tool.risk,
            tool_required_mode=tool.required_mode,
            confirmed=confirmed,
            confirmation_kind=confirmation_kind,
        )
        if self.undo_manager is not None and result.status == ActionStatus.SUCCESS:
            self.undo_manager.record_action_result(result)
        return result

    def simulate(
        self,
        tool_name: str,
        args: dict[str, Any] | None = None,
        original_command: str = "",
        confirmed: bool = False,
        confirmation_kind: str | None = None,
    ) -> ActionResult:
        action_id = str(uuid.uuid4())
        clean_args = args or {}
        tool = self.registry.get(tool_name)
        if tool is None:
            result = ActionResult(
                action_id=action_id,
                tool_name=tool_name,
                status=ActionStatus.NOT_FOUND,
                message=f"Tool not found: {tool_name}",
            )
            result = with_action_feedback(result)
            self.logger.action(
                {"event": "simulation_result", "original_command": original_command, "result": result.to_dict()}
            )
            return result

        if self.state.emergency_stop_active and tool.risk != RiskLevel.READ_ONLY:
            result = ActionResult(
                action_id=action_id,
                tool_name=tool_name,
                status=ActionStatus.BLOCKED,
                message="Emergency stop is active. Non-read-only actions are blocked.",
                data={"mode": self.state.mode.value, "args": clean_args},
            )
            result = with_action_feedback(result)
            self.logger.action(
                {"event": "simulation_result", "original_command": original_command, "result": result.to_dict()}
            )
            return result

        decision = evaluate_permission(
            current_mode=self.state.mode,
            tool_required_mode=tool.required_mode,
            risk=tool.risk,
            confirmed=confirmed,
            confirmation_kind=confirmation_kind,
        )
        if not decision.allowed:
            status = ActionStatus.NEEDS_CONFIRMATION if decision.requires_confirmation else ActionStatus.BLOCKED
            result = ActionResult(
                action_id=action_id,
                tool_name=tool_name,
                status=status,
                message=f"Simulation: {decision.reason}",
                requires_confirmation=decision.requires_confirmation,
                required_confirmation=decision.required_confirmation,
                data={"required_mode": decision.required_mode.value, "current_mode": self.state.mode.value},
            )
            result = with_action_feedback(result)
            self.logger.action(
                {"event": "simulation_result", "original_command": original_command, "result": result.to_dict()}
            )
            return result

        result = ActionResult(
            action_id=action_id,
            tool_name=tool_name,
            status=ActionStatus.SUCCESS,
            message=f"Simulation passed for {tool_name}; no handler executed.",
            data={"args": clean_args, "risk": tool.risk.value, "required_mode": tool.required_mode.value},
            verification={"simulated": True, "handler_executed": False},
            reversible=False,
        )
        result = with_action_feedback(result)
        self.logger.action(
            {"event": "simulation_result", "original_command": original_command, "result": result.to_dict()}
        )
        return result

    def _log_result(
        self,
        result: ActionResult,
        args: dict[str, Any],
        original_command: str,
        tool_risk: RiskLevel | None = None,
        tool_required_mode: PermissionMode | None = None,
        confirmed: bool = False,
        confirmation_kind: str | None = None,
    ) -> None:
        visible_args = {key: value for key, value in args.items() if not str(key).startswith("__")}
        parsed_intent = args.get("__parsed_intent")
        action_plan = args.get("__action_plan")
        risk_level = tool_risk.value if tool_risk is not None else None
        required_confirmation = (
            result.required_confirmation
            or (confirmation_for_risk(tool_risk) if tool_risk is not None else None)
        )
        self.logger.action(
            {
                "event": "action_result",
                "original_command": original_command,
                "normalized_command": " ".join(original_command.lower().split()),
                "parsed_intent": parsed_intent,
                "action_plan": action_plan,
                "tool_name": result.tool_name,
                "tool_or_connector": result.tool_name,
                "args_summary": visible_args,
                "risk_level": risk_level,
                "required_mode": tool_required_mode.value if tool_required_mode is not None else None,
                "confirmation_required": required_confirmation is not None or result.requires_confirmation,
                "confirmation_result": {
                    "confirmed": confirmed,
                    "kind": confirmation_kind,
                    "required": required_confirmation,
                },
                "mode": self.state.mode.value,
                "emergency_stop_active": self.state.emergency_stop_active,
                "execution_result": result.status.value,
                "verification_result": result.verification,
                "error_message": result.message if result.status == ActionStatus.ERROR else None,
                "reversible": result.reversible,
                "result": result.to_dict(),
            }
        )
