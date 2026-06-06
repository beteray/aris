from __future__ import annotations

import os
from typing import Any
from pathlib import Path

from jarvis.backend.action_types import ActionStatus, ToolExecution
from jarvis.backend.safety import LaunchSafetyClass, classify_launch_target
from jarvis.backend.tool_registry import ToolContext
from jarvis.connectors.windows_connector import WindowsConnector


def app_discovery_scan_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.app_discovery is None:
        return ToolExecution.not_configured("Universal app discovery is unavailable.")
    data = context.app_discovery.scan(include_known_locations=bool(args.get("include_known_locations", True)))
    return ToolExecution.success(
        f"Przeskanowałem bezpieczne źródła aplikacji. Indeks zawiera {data['after']} wpisów.",
        data=data,
        verification={"verified": True, "apps_launched": False, "full_disk_scanned": False},
    )


def app_discovery_list_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.app_discovery is None:
        return ToolExecution.not_configured("Universal app discovery is unavailable.")
    apps = [entry.to_dict() for entry in context.app_discovery.list_apps()]
    return ToolExecution.success(
        f"Indeks aplikacji zawiera {len(apps)} wpisów.",
        data={"apps": apps, "count": len(apps)},
        verification={"verified": True},
    )


def app_discovery_details_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.app_discovery is None:
        return ToolExecution.not_configured("Universal app discovery is unavailable.")
    name = str(args.get("app", "")).strip()
    matches = context.app_discovery.resolve(name, rescan=False)
    if not matches:
        return ToolExecution.not_configured(f"Nie znalazłem aplikacji {name}.")
    return ToolExecution.success(
        f"Znalazłem {len(matches)} pasujących wpisów.",
        data={"apps": [entry.to_dict() for entry in matches]},
        verification={"verified": True},
    )


def app_learn_active_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.app_learning is None:
        return ToolExecution.not_configured("App learning is unavailable.")
    result = context.app_learning.teach_active(
        name=str(args.get("name", "")),
        aliases=[str(item) for item in args.get("aliases", [])] if isinstance(args.get("aliases", []), list) else [],
        user_approved=bool(args.get("user_approved", False)),
    )
    if result.get("status") != "LEARNED":
        return ToolExecution.not_configured(str(result.get("message", "No active application detected.")), data=result)
    return ToolExecution.success(str(result["message"]), data=result, verification={"verified": True, "launched": False})


def app_learn_path_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.app_learning is None:
        return ToolExecution.not_configured("App learning is unavailable.")
    try:
        entry = context.app_learning.teach_path(
            str(args.get("path", "")),
            name=str(args.get("name", "")),
            aliases=[str(item) for item in args.get("aliases", [])] if isinstance(args.get("aliases", []), list) else [],
            user_approved=bool(args.get("__confirmed", False)),
        )
    except ValueError as exc:
        return ToolExecution.error(str(exc))
    return ToolExecution.success(
        f"Zapisałem aplikację {entry.display_name}.",
        data={"app": entry.to_dict()},
        verification={"verified": True, "launched": False, "user_approved": entry.user_approved},
    )


def app_alias_add_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.app_learning is None:
        return ToolExecution.not_configured("App learning is unavailable.")
    try:
        entry = context.app_learning.add_alias(str(args.get("app_id", "")), str(args.get("alias", "")))
    except (KeyError, ValueError) as exc:
        return ToolExecution.error(str(exc))
    return ToolExecution.success("Alias aplikacji zapisany.", data={"app": entry.to_dict()}, verification={"verified": True})


def app_registry_remove_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.app_discovery is None:
        return ToolExecution.not_configured("Universal app discovery is unavailable.")
    app_id = str(args.get("app_id", "")).strip()
    removed = context.app_discovery.registry.remove(app_id)
    if not removed:
        return ToolExecution.not_configured(f"Application registry entry not found: {app_id}")
    return ToolExecution.success("Application registry entry removed.", data={"app_id": app_id}, verification={"verified": True})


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
    direct_path = Path(os.path.expandvars(app_name)).expanduser()
    if context.app_discovery is not None and not direct_path.exists():
        result = context.app_discovery.launch(app_name)
        status = str(result.get("status", "FAILED"))
        verification = {"verified": bool(result.get("verified")), "universal_app_discovery": True, "launch_status": status}
        if status == "VERIFIED":
            return ToolExecution.success(str(result["message"]), data=result, verification=verification)
        if status == "LAUNCHED_UNVERIFIED":
            return ToolExecution.success(str(result["message"]), data=result, verification=verification)
        if status == "NOT_FOUND":
            return ToolExecution.not_configured(str(result["message"]), data=result)
        if status == "AMBIGUOUS":
            return ToolExecution(status=ActionStatus.BLOCKED, message=str(result["message"]), data=result, verification=verification)
        if status == "BLOCKED":
            return ToolExecution(status=ActionStatus.BLOCKED, message=str(result["message"]), data=result, verification=verification)
        return ToolExecution.error(str(result.get("message", "Application launch failed.")), data=result)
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
