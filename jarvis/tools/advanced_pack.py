from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.permissions import RiskLevel
from jarvis.backend.status import FeatureStatus
from jarvis.backend.tool_registry import ToolContext


def _required(value: Any, name: str) -> Any:
    if value is None:
        raise RuntimeError(f"{name} is not available.")
    return value


def trust_rules_list_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        data = _required(context.trust_rules, "Trust Rules").snapshot()
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success("Trust Rules loaded.", data=data, verification={"verified": True})


def trust_rules_set_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        data = _required(context.trust_rules, "Trust Rules").set_rule(
            str(args.get("tool_name", "")),
            str(args.get("rule", "")),
        )
    except (RuntimeError, ValueError) as exc:
        return ToolExecution.error(str(exc))
    return ToolExecution.success("Trust Rule updated.", data=data, verification={"verified": True})


def trust_rules_remove_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        data = _required(context.trust_rules, "Trust Rules").remove_rule(str(args.get("tool_name", "")))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success("Trust Rule removed.", data=data, verification={"verified": True})


def privacy_mode_set_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        data = _required(context.trust_rules, "Trust Rules").set_privacy_mode(bool(args.get("enabled", True)))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success("Privacy Mode updated.", data=data, verification={"verified": True})


def autopilot_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        data = _required(context.autopilot, "Autopilot").status()
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success("Autopilot status loaded.", data=data, verification={"verified": True})


def autopilot_set_enabled_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        state = _required(context.trust_rules, "Trust Rules").set_autopilot_enabled(bool(args.get("enabled", False)))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        "Autopilot enabled state updated.",
        data={"autopilot_enabled": state["autopilot_enabled"], "privacy_mode": state["privacy_mode"]},
        verification={"verified": True},
    )


def autopilot_execute_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    target = str(args.get("tool_name", "")).strip()
    if not target:
        return ToolExecution.error("Missing required argument: tool_name")
    target_args = args.get("args", {})
    if not isinstance(target_args, dict):
        return ToolExecution.error("args must be an object.")
    try:
        result = _required(context.autopilot, "Autopilot").execute(
            target,
            args=target_args,
            original_command=str(args.get("original_command", f"autopilot {target}")),
        )
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    if result.status.value == "SUCCESS":
        return ToolExecution.success(
            "Autopilot action completed through the Action Broker.",
            data={"result": result.to_dict()},
            verification={"verified": True, "used_action_broker": True},
        )
    return ToolExecution(
        status=result.status,
        message=result.message,
        data={"result": result.to_dict()},
        verification=result.verification,
        requires_confirmation=result.requires_confirmation,
        required_confirmation=result.required_confirmation,
    )


def action_firewall_evaluate_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    tool_name = str(args.get("tool_name", "")).strip()
    if not tool_name:
        return ToolExecution.error("Missing required argument: tool_name")
    try:
        risk = RiskLevel.from_value(str(args.get("risk", "READ_ONLY")))
        decision = _required(context.action_firewall, "Action Firewall").evaluate(
            tool_name,
            risk,
            args.get("args", {}) if isinstance(args.get("args", {}), dict) else {},
            autopilot=bool(args.get("autopilot", False)),
            confirmed=bool(args.get("confirmed", False)),
            confirmation_kind=args.get("confirmation_kind"),
        )
    except (RuntimeError, KeyError, ValueError) as exc:
        return ToolExecution.error(str(exc))
    return ToolExecution.success(
        "Action Firewall evaluation completed.",
        data={"decision": decision.to_dict()},
        verification={"verified": True},
    )


def goals_list_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        goals = _required(context.goals, "Goal System").list_goals(status=args.get("status"))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success("Goals loaded.", data={"goals": goals}, verification={"verified": True, "count": len(goals)})


def goals_create_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        goal = _required(context.goals, "Goal System").create(
            str(args.get("title", "")),
            str(args.get("description", "")),
        )
    except (RuntimeError, ValueError) as exc:
        return ToolExecution.error(str(exc))
    return ToolExecution.success("Goal created.", data={"goal": goal}, reversible=False, verification={"verified": True})


def goals_set_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        goal = _required(context.goals, "Goal System").set_status(
            str(args.get("goal_id", "")),
            str(args.get("status", "")),
        )
    except (RuntimeError, ValueError) as exc:
        return ToolExecution.error(str(exc))
    return ToolExecution.success("Goal status updated.", data={"goal": goal}, verification={"verified": True})


def task_planner_plan_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        plan = _required(context.task_planner, "Task Planner").plan(str(args.get("objective", "")))
    except (RuntimeError, ValueError) as exc:
        return ToolExecution.error(str(exc))
    return ToolExecution.success(
        "Task plan prepared.",
        data={"plan": plan},
        verification={"verified": True, "executes_now": False},
    )


def next_best_step_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        suggestion = _required(context.next_best_step, "Next Best Step").suggest()
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        "Next best step prepared.",
        data=suggestion,
        verification={"verified": True, "executes_now": False},
    )


def quality_critic_review_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        review = _required(context.quality_critic, "Quality Critic").review(limit=int(args.get("limit", 100)))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success("Quality review completed.", data=review, verification={"verified": True})


def brain_dashboard_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    checks = []
    if context.health_monitor is not None:
        checks = [check.to_dict() for check in context.health_monitor.run_checks().checks]
    counts: dict[str, int] = {}
    for check in checks:
        status = str(check.get("status", "UNKNOWN"))
        counts[status] = counts.get(status, 0) + 1
    data = {
        "health_counts": counts,
        "autopilot": context.autopilot.status() if context.autopilot is not None else None,
        "trust_rules": context.trust_rules.snapshot() if context.trust_rules is not None else None,
        "active_goals": context.goals.list_goals(status="ACTIVE") if context.goals is not None else [],
        "quality": context.quality_critic.review(limit=50) if context.quality_critic is not None else None,
        "next_best_step": context.next_best_step.suggest() if context.next_best_step is not None else None,
        "hidden_automation": False,
    }
    return ToolExecution.success("Brain Dashboard loaded.", data=data, verification={"verified": True})


def setup_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        status = _required(context.setup_assistant, "Setup Assistant").status()
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success("Setup status loaded.", data=status, verification={"verified": True})


def setup_plan_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        plan = _required(context.setup_assistant, "Setup Assistant").plan(str(args.get("category", "all")))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        "Setup plan prepared.",
        data=plan,
        verification={"verified": True, "will_execute": False},
    )


def self_repair_plan_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        plan = _required(context.setup_assistant, "Setup Assistant").self_repair_plan()
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        "Self-Repair diagnosis and plan prepared.",
        data=plan,
        verification={"verified": True, "will_execute": False, "installs_silently": False},
    )
