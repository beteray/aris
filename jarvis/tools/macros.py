from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext


def set_macro_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.macros is None:
        return ToolExecution.not_configured("Macro store is not available.")
    entry = context.macros.set_macro(str(args.get("name", "")), str(args.get("expansion", "")))
    return ToolExecution.success(
        "Macro saved.",
        data={"macro": entry.to_dict()},
        verification={"verified": True, "macro": entry.name},
    )


def list_macros_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.macros is None:
        return ToolExecution.not_configured("Macro store is not available.")
    return ToolExecution.success(
        "Macros loaded.",
        data={"macros": context.macros.to_dict()},
        verification={"verified": True},
    )
