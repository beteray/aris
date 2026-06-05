from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext


def undo_last_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.undo_manager is None:
        return ToolExecution.not_configured("Undo manager is not available.")
    return context.undo_manager.undo_last()
