from __future__ import annotations

from jarvis.backend.permissions import PermissionMode, RiskLevel
from jarvis.backend.tool_registry import ToolRegistry, ToolSpec
from jarvis.tools.aliases import list_aliases_tool, set_alias_tool
from jarvis.tools.android_bridge import (
    android_adb_status_tool,
    android_kdeconnect_ping_tool,
    android_kdeconnect_share_tool,
    android_localsend_launch_tool,
    android_scrcpy_launch_tool,
    android_send_file_tool,
    android_send_text_tool,
    android_status_tool,
    android_syncthing_send_text_tool,
)
from jarvis.tools.android_notifications import send_ntfy_notification_tool
from jarvis.tools.app_connectors import (
    app_connector_launch_tool,
    app_connector_list_tool,
    app_connector_status_tool,
    connector_builder_create_tool,
    connector_builder_inspect_process_tool,
    connector_builder_list_tool,
    connector_builder_teach_macro_tool,
    vscode_open_path_tool,
)
from jarvis.tools.app_control import launch_app_tool
from jarvis.tools.browser_control import open_url_tool
from jarvis.tools.file_manager import (
    file_allowed_folders_tool,
    file_backup_file_tool,
    file_backup_folder_tool,
    file_bulk_move_to_recycle_bin_tool,
    file_copy_tool,
    file_create_folder_tool,
    file_create_text_file_tool,
    file_extract_zip_tool,
    file_find_large_tool,
    file_find_recent_tool,
    file_folder_size_tool,
    file_info_tool,
    file_list_folder_tool,
    file_move_to_recycle_bin_tool,
    file_move_tool,
    file_open_file_tool,
    file_open_folder_tool,
    file_overwrite_file_tool,
    file_permanent_delete_tool,
    file_preview_text_tool,
    file_organize_simulation_tool,
    file_rename_tool,
    file_search_tool,
    file_zip_tool,
)
from jarvis.tools.macros import list_macros_tool, set_macro_tool
from jarvis.tools.memory_tools import save_correction_memory_tool
from jarvis.tools.notes import create_note_tool, list_notes_tool
from jarvis.tools.system_status import system_status_tool
from jarvis.tools.undo import undo_last_tool


def register_phase1_tools(registry: ToolRegistry) -> None:
    registry.register(
        ToolSpec(
            name="system.status",
            description="Collect read-only system status.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=system_status_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="notes.create",
            description="Create a local SQLite note.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=create_note_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="notes.list",
            description="List local notes.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=list_notes_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="app.launch",
            description="Launch a configured app or executable through the Windows connector.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=launch_app_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="browser.open_url",
            description="Open a full http/https URL in the default browser.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=open_url_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="android.ntfy_send",
            description="Send a notification through configured ntfy.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=send_ntfy_notification_tool,
        )
    )


def register_phase2_tools(registry: ToolRegistry) -> None:
    registry.register(
        ToolSpec(
            name="aliases.set",
            description="Create or update a local alias.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=set_alias_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="aliases.list",
            description="List local aliases.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=list_aliases_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="macros.set",
            description="Create or update a local macro expansion.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=set_macro_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="macros.list",
            description="List local macros.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=list_macros_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="undo.last",
            description="Undo the last reversible Jarvis action.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=undo_last_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="memory.correction",
            description="Store a local correction memory.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=save_correction_memory_tool,
        )
    )


def register_phase3_tools(registry: ToolRegistry) -> None:
    registry.register(
        ToolSpec(
            name="android.status",
            description="Read Android bridge statuses.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=android_status_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="android.send_text",
            description="Send text to Android through ntfy or Syncthing.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=android_send_text_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="android.syncthing_send_text",
            description="Write text into the configured Syncthing shared folder.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=android_syncthing_send_text_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="android.send_file",
            description="Send a file to Android through Syncthing or ADB.",
            risk=RiskLevel.MEDIUM_RISK,
            required_mode=PermissionMode.CONTROL,
            handler=android_send_file_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="android.adb_status",
            description="Read ADB availability and connected devices.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=android_adb_status_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="android.kdeconnect_ping",
            description="Ping the configured or first KDE Connect device.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=android_kdeconnect_ping_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="android.kdeconnect_share",
            description="Share a URL or file through KDE Connect.",
            risk=RiskLevel.MEDIUM_RISK,
            required_mode=PermissionMode.CONTROL,
            handler=android_kdeconnect_share_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="android.scrcpy_launch",
            description="Launch scrcpy for the connected Android device.",
            risk=RiskLevel.MEDIUM_RISK,
            required_mode=PermissionMode.CONTROL,
            handler=android_scrcpy_launch_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="android.localsend_launch",
            description="Launch configured LocalSend app.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=android_localsend_launch_tool,
        )
    )


def register_phase4_tools(registry: ToolRegistry) -> None:
    registry.register(
        ToolSpec(
            name="app_connector.list",
            description="List application connectors and statuses.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=app_connector_list_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="app_connector.status",
            description="Read an application connector status.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=app_connector_status_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="app_connector.launch",
            description="Launch an application through its connector.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=app_connector_launch_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="vscode.open_path",
            description="Open an existing file or folder in VS Code.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=vscode_open_path_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="connector_builder.create",
            description="Create an experimental custom app connector manifest.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=connector_builder_create_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="connector_builder.list",
            description="List experimental custom app connector manifests.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=connector_builder_list_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="connector_builder.inspect_process",
            description="Inspect running processes by exact process name.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=connector_builder_inspect_process_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="connector_builder.teach_macro",
            description="Teach a custom connector phrase as a real local macro.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=connector_builder_teach_macro_tool,
        )
    )


def register_file_tools(registry: ToolRegistry) -> None:
    read_only_tools = [
        ("files.allowed_folders", "List file manager allowed folders.", file_allowed_folders_tool),
        ("files.list_folder", "List files in an allowed folder.", file_list_folder_tool),
        ("files.search", "Search file names inside allowed folders.", file_search_tool),
        ("files.info", "Read metadata for an allowed file or folder.", file_info_tool),
        ("files.preview_text", "Preview a small UTF-8 text file.", file_preview_text_tool),
        ("files.find_large", "Find large files inside allowed folders.", file_find_large_tool),
        ("files.find_recent", "Find recent files inside allowed folders.", file_find_recent_tool),
        ("files.folder_size", "Calculate an allowed folder size.", file_folder_size_tool),
        ("files.organize_simulation", "Dry-run an organization plan for an allowed folder.", file_organize_simulation_tool),
    ]
    for name, description, handler in read_only_tools:
        registry.register(
            ToolSpec(
                name=name,
                description=description,
                risk=RiskLevel.READ_ONLY,
                required_mode=PermissionMode.SAFE,
                handler=handler,
            )
        )

    low_risk_tools = [
        ("files.create_folder", "Create a folder inside allowed folders.", file_create_folder_tool),
        ("files.create_text_file", "Create a text file inside allowed folders.", file_create_text_file_tool),
        ("files.open_folder", "Open an allowed folder in the default app.", file_open_folder_tool),
        ("files.open_file", "Open an allowed file in the default app.", file_open_file_tool),
    ]
    for name, description, handler in low_risk_tools:
        registry.register(
            ToolSpec(
                name=name,
                description=description,
                risk=RiskLevel.LOW_RISK,
                required_mode=PermissionMode.ASSIST,
                handler=handler,
            )
        )

    medium_risk_tools = [
        ("files.rename", "Rename a file or folder inside allowed folders.", file_rename_tool),
        ("files.copy", "Copy a file or folder inside allowed folders.", file_copy_tool),
        ("files.move", "Move a file or folder inside allowed folders.", file_move_tool),
        ("files.zip", "Create a ZIP archive inside allowed folders.", file_zip_tool),
        ("files.extract_zip", "Extract a ZIP archive into an allowed folder.", file_extract_zip_tool),
        ("files.backup_file", "Create a timestamped backup of a file.", file_backup_file_tool),
        ("files.backup_folder", "Create a timestamped ZIP backup of a folder.", file_backup_folder_tool),
    ]
    for name, description, handler in medium_risk_tools:
        registry.register(
            ToolSpec(
                name=name,
                description=description,
                risk=RiskLevel.MEDIUM_RISK,
                required_mode=PermissionMode.CONTROL,
                handler=handler,
            )
        )

    high_risk_tools = [
        ("files.move_to_recycle_bin", "Move a path into Jarvis local recycle.", file_move_to_recycle_bin_tool),
        ("files.bulk_move_to_recycle_bin", "Move multiple paths into Jarvis local recycle.", file_bulk_move_to_recycle_bin_tool),
        ("files.overwrite_file", "Overwrite a file after creating a backup.", file_overwrite_file_tool),
    ]
    for name, description, handler in high_risk_tools:
        registry.register(
            ToolSpec(
                name=name,
                description=description,
                risk=RiskLevel.HIGH_RISK,
                required_mode=PermissionMode.CONTROL,
                handler=handler,
            )
        )

    registry.register(
        ToolSpec(
            name="files.permanent_delete",
            description="Permanently delete an allowed file or folder.",
            risk=RiskLevel.CRITICAL_RISK,
            required_mode=PermissionMode.ADMIN,
            handler=file_permanent_delete_tool,
        )
    )
