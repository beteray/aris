from __future__ import annotations

from pathlib import Path
from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.safety import SensitivityLevel, detect_sensitive_content
from jarvis.backend.status import FeatureStatus
from jarvis.backend.tool_registry import ToolContext
from jarvis.connectors.android_connector import (
    AndroidAdbConnector,
    AndroidKdeConnectConnector,
    AndroidLocalSendConnector,
    AndroidScrcpyConnector,
    AndroidSyncthingConnector,
)


ANDROID_IDS = [
    "android_ntfy",
    "android_syncthing",
    "android_kde_connect",
    "android_adb",
    "android_scrcpy",
    "android_localsend",
]


def _sensitive_send_gate(text: str, args: dict[str, Any]) -> ToolExecution | None:
    finding = detect_sensitive_content(text)
    if not finding.is_sensitive:
        return None
    required = "typed" if finding.level == SensitivityLevel.SEVERE_SECRET else "popup"
    confirmed = bool(args.get("__confirmed", False))
    kind = args.get("__confirmation_kind")
    ok = confirmed and (kind == "typed" if required == "typed" else kind in {"popup", "typed"})
    if ok:
        return None
    return ToolExecution.needs_confirmation(
        "To wygląda jak sekret. Nie wyślę tego bez potwierdzenia.",
        required_confirmation=required,
        data={
            "delivery_status": "BLOCKED_SENSITIVE",
            "sensitivity": finding.level.value,
            "reasons": finding.reasons,
        },
    )


def _file_sensitive_gate(path: Path, args: dict[str, Any]) -> ToolExecution | None:
    if path.suffix.lower() not in {".txt", ".md", ".json", ".env", ".ini", ".cfg", ".yaml", ".yml"}:
        return None
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")[:65536]
    except OSError:
        return None
    return _sensitive_send_gate(text, args)


def _bridge(context: ToolContext):
    if context.android_bridge is None:
        raise RuntimeError("Android bridge is not available.")
    return context.android_bridge


def android_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    report = _bridge(context).status(context.connectors)
    return ToolExecution.success(
        "Android status collected.",
        data=report,
        verification={"verified": True, "count": report["total_count"]},
    )


def android_send_text_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    title = str(args.get("title", "Jarvis"))
    message = str(args.get("message", "")).strip()
    if not message:
        return ToolExecution.error("Message cannot be empty.")
    sensitive = _sensitive_send_gate(message, args)
    if sensitive is not None:
        return sensitive

    return _bridge(context).send_text(title=title, message=message, connectors=context.connectors)


def android_syncthing_send_text_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connector = context.connectors.get("android_syncthing")
    if not isinstance(connector, AndroidSyncthingConnector):
        return ToolExecution.not_configured("Syncthing connector is not available.")
    message = str(args.get("message", ""))
    sensitive = _sensitive_send_gate(message, args)
    if sensitive is not None:
        return sensitive
    result = connector.send_text(title=str(args.get("title", "Jarvis")), text=message)
    return ToolExecution.success(
        "Text queued for Android through Syncthing.",
        data={"delivery_status": "QUEUED", **result},
        verification={
            "verified": bool(result.get("verified")),
            "path_exists": Path(str(result.get("path", ""))).exists(),
        },
    )


def android_send_file_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    source_value = str(args.get("source", "")).strip()
    if not source_value:
        return ToolExecution.error("Missing required argument: source")
    source = Path(source_value)
    sensitive = _file_sensitive_gate(source, args)
    if sensitive is not None:
        return sensitive
    return _bridge(context).send_file(source=source, connectors=context.connectors, remote_path=args.get("remote_path"))


def android_queue_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return ToolExecution.success(
        "Android queue loaded.",
        data=_bridge(context).queue_summary(),
        verification={"verified": True},
    )


def android_retry_queue_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _bridge(context).retry_queue(context.connectors)


def android_adb_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connector = context.connectors.get("android_adb")
    if not isinstance(connector, AndroidAdbConnector):
        return ToolExecution.not_configured("ADB connector is not available.")
    health = connector.health_check()
    data = health.to_dict()
    return ToolExecution.success(
        "ADB status checked.",
        data=data,
        verification={"verified": health.status in {FeatureStatus.WORKING, FeatureStatus.PARTIAL}},
    )


def android_kdeconnect_ping_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connector = context.connectors.get("android_kde_connect")
    if not isinstance(connector, AndroidKdeConnectConnector):
        return ToolExecution.not_configured("KDE Connect connector is not available.")
    result = connector.ping()
    return ToolExecution.success(
        "KDE Connect ping sent.",
        data=result,
        verification={"verified": bool(result.get("verified"))},
    )


def android_kdeconnect_share_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connector = context.connectors.get("android_kde_connect")
    if not isinstance(connector, AndroidKdeConnectConnector):
        return ToolExecution.not_configured("KDE Connect connector is not available.")
    result = connector.share(str(args.get("target", "")))
    return ToolExecution.success(
        "Shared through KDE Connect.",
        data=result,
        verification={"verified": bool(result.get("verified"))},
    )


def android_scrcpy_launch_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connector = context.connectors.get("android_scrcpy")
    if not isinstance(connector, AndroidScrcpyConnector):
        return ToolExecution.not_configured("scrcpy connector is not available.")
    result = connector.launch()
    return ToolExecution.success(
        "scrcpy launch requested.",
        data=result,
        verification={"verified": bool(result.get("verified"))},
    )


def android_localsend_launch_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connector = context.connectors.get("android_localsend")
    if not isinstance(connector, AndroidLocalSendConnector):
        return ToolExecution.not_configured("LocalSend connector is not available.")
    result = connector.launch()
    return ToolExecution.success(
        "LocalSend launch requested.",
        data=result,
        verification={"verified": bool(result.get("verified"))},
    )
