from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.safety import SensitivityLevel, detect_sensitive_content
from jarvis.backend.status import FeatureStatus
from jarvis.backend.tool_registry import ToolContext
from jarvis.connectors.android_connector import AndroidNtfyConnector


def send_ntfy_notification_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connector = context.connectors.get("android_ntfy")
    if not isinstance(connector, AndroidNtfyConnector):
        return ToolExecution.not_configured("Android ntfy connector is not available.")
    health = connector.health_check()
    if health.status == FeatureStatus.NOT_CONFIGURED:
        return ToolExecution.not_configured(
            health.message,
            data={"delivery_status": "NOT_CONFIGURED", **health.details},
        )
    title = str(args.get("title", "Jarvis"))
    message = str(args.get("message", "")).strip()
    finding = detect_sensitive_content(message)
    if finding.is_sensitive:
        required = "typed" if finding.level == SensitivityLevel.SEVERE_SECRET else "popup"
        confirmed = bool(args.get("__confirmed", False))
        kind = args.get("__confirmation_kind")
        ok = confirmed and (kind == "typed" if required == "typed" else kind in {"popup", "typed"})
        if not ok:
            return ToolExecution.needs_confirmation(
                "To wygląda jak sekret. Nie wyślę tego bez potwierdzenia.",
                required_confirmation=required,
                data={
                    "delivery_status": "BLOCKED_SENSITIVE",
                    "sensitivity": finding.level.value,
                    "reasons": finding.reasons,
                },
            )
    result = connector.send_notification(title=title, message=message)
    return ToolExecution.success(
        "ntfy notification sent.",
        data={"delivery_status": "SENT", **result},
        verification={"verified": bool(result.get("verified")), "status_code": result.get("status_code")},
    )
