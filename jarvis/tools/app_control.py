from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ActionStatus, ToolExecution
from jarvis.backend.safety import LaunchSafetyClass, classify_launch_target
from jarvis.backend.tool_registry import ToolContext
from jarvis.connectors.windows_connector import WindowsConnector


def _confirmation_ok(required: str | None, confirmed: bool, kind: str | None) -> bool:
    if required is None:
        return True
    if not confirmed:
        return False
    if required == "typed":
        return kind == "typed"
    if required == "popup":
        return kind in {"popup", "typed"}
    return False


def _known_launch_targets(context: ToolContext) -> set[str]:
    targets = set(context.config.app_aliases)
    for connector in context.connectors.list_connectors():
        targets.add(str(connector.connector_id).lower())
        targets.add(str(connector.display_name).lower())
    return targets


def _configured_launch_targets(context: ToolContext) -> set[str]:
    targets = set()
    for key, value in context.config.app_aliases.items():
        targets.add(str(key).lower())
        targets.add(str(value).lower())
    return targets


def launch_app_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    app_name = str(args.get("app", "")).strip()
    if not app_name:
        return ToolExecution.error("Missing required argument: app")
    safety = classify_launch_target(
        app_name,
        known_targets=_known_launch_targets(context),
        configured_targets=_configured_launch_targets(context),
    )
    safety_data = {
        "launch_safety": safety.safety_class.value,
        "safety_reason": safety.reason,
        "required_confirmation": safety.required_confirmation,
    }
    if safety.safety_class == LaunchSafetyClass.BLOCKED or not safety.allowed:
        return ToolExecution(
            status=ActionStatus.BLOCKED,
            message=safety.reason,
            data=safety_data,
        )
    if not _confirmation_ok(
        safety.required_confirmation,
        bool(args.get("__confirmed", False)),
        args.get("__confirmation_kind"),
    ):
        return ToolExecution.needs_confirmation(
            f"{safety.reason} Confirm launch before continuing.",
            required_confirmation=safety.required_confirmation or "popup",
            data=safety_data,
        )
    connector = context.connectors.get("windows")
    if not isinstance(connector, WindowsConnector):
        return ToolExecution.not_configured("Windows connector is not available.")
    result = connector.launch_app(app_name)
    return ToolExecution.success(
        f"Launch requested for {app_name}.",
        data={**result, **safety_data},
        verification={"verified": bool(result.get("verified")), "note": result.get("verification_note")},
    )
