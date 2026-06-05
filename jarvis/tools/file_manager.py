from __future__ import annotations

from typing import Any, Callable

from jarvis.backend.action_types import ActionStatus, ToolExecution
from jarvis.backend.file_manager import FileManagerBlocked, FileManagerError, SafeFileManager
from jarvis.backend.tool_registry import ToolContext


def _manager(context: ToolContext) -> SafeFileManager:
    if context.file_manager is None:
        raise FileManagerError("File manager is not available.")
    return context.file_manager


def _run(context: ToolContext, action: Callable[[SafeFileManager], dict[str, Any]], message: str, reversible: bool = False) -> ToolExecution:
    try:
        data = action(_manager(context))
    except FileManagerBlocked as exc:
        return ToolExecution(status=ActionStatus.BLOCKED, message=str(exc), data={"module": "file_manager"})
    except FileManagerError as exc:
        return ToolExecution.error(str(exc), data={"module": "file_manager"})
    return ToolExecution.success(message, data=data, reversible=reversible, verification={"verified": True, **data})


def file_allowed_folders_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(context, lambda manager: manager.list_allowed_folders(), "Allowed folders loaded.")


def file_list_folder_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(context, lambda manager: manager.list_folder(args.get("path", "project"), limit=int(args.get("limit", 200))), "Folder listed.")


def file_search_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.search_files(str(args.get("query", "")), folder=args.get("folder"), limit=int(args.get("limit", 50))),
        "File search completed.",
    )


def file_info_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(context, lambda manager: manager.file_info(args.get("path", "")), "File info loaded.")


def file_preview_text_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.preview_text_file(args.get("path", ""), max_chars=int(args.get("max_chars", 4000))),
        "Text preview loaded.",
    )


def file_find_large_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.find_large_files(args.get("folder"), min_bytes=int(args.get("min_bytes", 10_000_000)), limit=int(args.get("limit", 50))),
        "Large file search completed.",
    )


def file_find_recent_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.find_recent_files(args.get("folder"), days=int(args.get("days", 7)), limit=int(args.get("limit", 50))),
        "Recent file search completed.",
    )


def file_folder_size_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(context, lambda manager: manager.calculate_folder_size(args.get("path", "project")), "Folder size calculated.")


def file_create_folder_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(context, lambda manager: manager.create_folder(args.get("path", "")), "Folder created.", reversible=True)


def file_create_text_file_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.create_text_file(args.get("path", ""), str(args.get("content", ""))),
        "Text file created.",
        reversible=True,
    )


def file_open_folder_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(context, lambda manager: manager.open_path(args.get("path", "")), "Folder opened.")


def file_open_file_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(context, lambda manager: manager.open_path(args.get("path", "")), "File opened.")


def file_rename_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.rename_file(args.get("path", ""), str(args.get("new_name", ""))),
        "Path renamed.",
        reversible=True,
    )


def file_copy_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.copy_file(args.get("source", ""), args.get("destination", "")),
        "Path copied.",
        reversible=True,
    )


def file_move_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.move_file(args.get("source", ""), args.get("destination", "")),
        "Path moved.",
        reversible=True,
    )


def file_zip_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.create_zip(args.get("source", ""), args.get("destination", "")),
        "ZIP archive created.",
        reversible=True,
    )


def file_extract_zip_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.extract_zip(args.get("source", ""), args.get("destination", "")),
        "ZIP archive extracted.",
    )


def file_organize_simulation_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.organize_folder_simulation(args.get("folder", "downloads"), forbid_delete=bool(args.get("forbid_delete", True))),
        "Folder organization dry-run completed.",
    )


def file_backup_file_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(context, lambda manager: manager.backup_file(args.get("path", "")), "File backup created.", reversible=True)


def file_backup_folder_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(context, lambda manager: manager.backup_folder(args.get("path", "")), "Folder backup created.", reversible=True)


def file_overwrite_file_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.overwrite_file(args.get("path", ""), str(args.get("content", ""))),
        "File overwritten after backup.",
        reversible=True,
    )


def file_move_to_recycle_bin_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(
        context,
        lambda manager: manager.move_to_recycle_bin(args.get("path", "")),
        "Path moved to Jarvis local recycle.",
        reversible=True,
    )


def file_bulk_move_to_recycle_bin_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    paths = args.get("paths", [])
    if not isinstance(paths, list):
        return ToolExecution.error("paths must be a list.")
    moved: list[dict[str, Any]] = []
    manager = _manager(context)
    try:
        for path in paths:
            moved.append(manager.move_to_recycle_bin(path))
    except FileManagerBlocked as exc:
        return ToolExecution(status=ActionStatus.BLOCKED, message=str(exc), data={"moved": moved})
    except FileManagerError as exc:
        return ToolExecution.error(str(exc), data={"moved": moved})
    return ToolExecution.success("Paths moved to Jarvis local recycle.", data={"moved": moved}, reversible=False)


def file_permanent_delete_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _run(context, lambda manager: manager.permanent_delete(args.get("path", "")), "Path permanently deleted.")
