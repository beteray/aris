from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext


def save_correction_memory_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    from_value = str(args.get("from", "")).strip()
    to_value = str(args.get("to", "")).strip()
    last_command = str(args.get("last_command", "")).strip()
    if not to_value:
        return ToolExecution.error("Correction target cannot be empty.")
    content = f"from={from_value}; to={to_value}; last_command={last_command}"
    entry = context.memory.create_memory(
        memory_type="correction_memory",
        title=f"Correction to {to_value}",
        content=content,
        source="ncu_correction",
        confidence=0.65,
    )
    context.logger.memory({"event": "correction_saved", "memory_id": entry.id, "from": from_value, "to": to_value})
    return ToolExecution.success(
        "Correction saved.",
        data={"memory": entry.to_dict(), "from": from_value, "to": to_value, "last_command": last_command},
        verification={"verified": True, "memory_id": entry.id},
    )
