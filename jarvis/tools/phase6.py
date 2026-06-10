from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.status import FeatureStatus
from jarvis.backend.tool_registry import ToolContext


def _planner(context: ToolContext) -> Any:
    if context.mode_planner is None:
        raise RuntimeError("Mode planner is not available.")
    return context.mode_planner


def _routines(context: ToolContext) -> Any:
    if context.routines is None:
        raise RuntimeError("Routine store is not available.")
    return context.routines


def _today(context: ToolContext) -> Any:
    if context.today_center is None:
        raise RuntimeError("Today Center is not available.")
    return context.today_center


def _mode_plan_tool(mode: str, context: ToolContext) -> ToolExecution:
    try:
        plan = _planner(context).plan(mode)
    except ValueError as exc:
        return ToolExecution.error(str(exc))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        f"{plan.title} prepared.",
        data={"plan": plan.to_dict(), "capability_status": FeatureStatus.PARTIAL.value},
        verification={"verified": True, "hidden_automation": False, "executes_now": False},
    )


def mode_gaming_plan_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _mode_plan_tool("gaming", context)


def mode_streaming_plan_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _mode_plan_tool("streaming", context)


def mode_focus_plan_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _mode_plan_tool("focus", context)


def mode_school_plan_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _mode_plan_tool("school", context)


def routines_list_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        routines = [routine.to_dict() for routine in _routines(context).list_routines()]
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        "Routines loaded.",
        data={"routines": routines, "hidden_automation": False, "capability_status": FeatureStatus.PARTIAL.value, "execution_available": False},
        verification={"verified": True, "count": len(routines)},
    )


def routines_set_enabled_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    name = str(args.get("name", "")).strip()
    if not name:
        return ToolExecution.error("Missing required argument: name")
    enabled = bool(args.get("enabled", False))
    try:
        routine = _routines(context).set_enabled(name, enabled)
    except ValueError as exc:
        return ToolExecution.error(str(exc))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        "Routine enabled state updated.",
        data={"routine": routine.to_dict(), "hidden_automation": False, "capability_status": FeatureStatus.PARTIAL.value, "execution_available": False},
        verification={"verified": True, "enabled": enabled},
    )


def routines_preview_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    name = str(args.get("name", "")).strip()
    if not name:
        return ToolExecution.error("Missing required argument: name")
    try:
        preview = _routines(context).preview(name)
    except ValueError as exc:
        return ToolExecution.error(str(exc))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        "Routine preview prepared.",
        data={**preview, "capability_status": FeatureStatus.PARTIAL.value, "execution_available": False},
        verification={"verified": True, "will_execute": False},
    )


def today_snapshot_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        snapshot = _today(context).snapshot()
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        "Today snapshot loaded.",
        data={"snapshot": snapshot},
        verification={"verified": True, "hidden_automation": False},
    )


def today_next_step_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        next_step = _today(context).next_step()
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        "Today next step prepared.",
        data=next_step,
        verification={"verified": True, "executes_now": False},
    )
