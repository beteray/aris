from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext


def set_alias_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.aliases is None:
        return ToolExecution.not_configured("Alias store is not available.")
    entry = context.aliases.set_alias(str(args.get("alias", "")), str(args.get("target", "")))
    return ToolExecution.success(
        "Alias saved.",
        data={"alias": entry.to_dict()},
        verification={"verified": True, "alias": entry.alias},
    )


def list_aliases_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.aliases is None:
        return ToolExecution.not_configured("Alias store is not available.")
    return ToolExecution.success(
        "Aliases loaded.",
        data={"aliases": context.aliases.to_dict()},
        verification={"verified": True},
    )
