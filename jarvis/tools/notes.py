from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext


def create_note_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    title = str(args.get("title", "Jarvis note"))
    content = str(args.get("content", "")).strip()
    note = context.memory.create_note(title=title, content=content)
    return ToolExecution.success(
        "Note saved.",
        data={"note": note.to_dict()},
        reversible=True,
        verification={"verified": True, "note_id": note.id},
    )


def list_notes_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    limit = int(args.get("limit", 20))
    notes = [note.to_dict() for note in context.memory.list_notes(limit=limit)]
    return ToolExecution.success(
        "Notes loaded.",
        data={"notes": notes},
        verification={"verified": True, "count": len(notes)},
    )
