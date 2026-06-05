from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext
from jarvis.connectors.browser_connector import BrowserConnector


def open_url_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    url = str(args.get("url", "")).strip()
    if not url:
        return ToolExecution.error("Missing required argument: url")
    connector = context.connectors.get("browser")
    if not isinstance(connector, BrowserConnector):
        return ToolExecution.not_configured("Browser connector is not available.")
    result = connector.open_url(url)
    return ToolExecution.success(
        "Browser open request accepted.",
        data=result,
        verification={"verified": bool(result.get("verified")), "note": result.get("verification_note")},
    )
