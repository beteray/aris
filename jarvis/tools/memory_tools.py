from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext


def save_memory_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    content = str(args.get("content", "")).strip()
    if not content:
        return ToolExecution.error("Memory content cannot be empty.")
    entry = context.memory.create_memory(
        memory_type=str(args.get("type", "user_memory")),
        title=str(args.get("title", "A.R.I.S. memory")),
        content=content,
        source=str(args.get("source", "action_broker")),
    )
    return ToolExecution.success(
        "Memory saved.",
        data={"memory": entry.to_dict()},
        verification={"verified": True, "memory_id": entry.id},
    )


def list_memories_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    memories = [
        item.to_dict()
        for item in context.memory.list_memories(
            memory_type=str(args.get("type", "")).strip() or None,
            limit=int(args.get("limit", 20)),
        )
    ]
    return ToolExecution.success(
        "Memories loaded.",
        data={"memories": memories},
        verification={"verified": True, "count": len(memories)},
    )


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
