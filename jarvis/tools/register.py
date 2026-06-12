from __future__ import annotations

from jarvis.backend.permissions import PermissionMode, RiskLevel
from jarvis.backend.tool_registry import ToolRegistry, ToolSpec
from jarvis.tools.aliases import list_aliases_tool, set_alias_tool
from jarvis.tools.android_bridge import (
    android_adb_status_tool,
    android_kdeconnect_ping_tool,
    android_kdeconnect_share_tool,
    android_localsend_launch_tool,
    android_queue_tool,
    android_retry_queue_tool,
    android_scrcpy_launch_tool,
    android_send_file_tool,
    android_send_text_tool,
    android_status_tool,
    android_syncthing_send_text_tool,
)
from jarvis.tools.android_notifications import send_ntfy_notification_tool
from jarvis.tools.advanced_pack import (
    action_firewall_evaluate_tool,
    autopilot_execute_tool,
    autopilot_set_enabled_tool,
    autopilot_status_tool,
    brain_dashboard_tool,
    goals_create_tool,
    goals_list_tool,
    goals_set_status_tool,
    next_best_step_tool,
    privacy_mode_set_tool,
    quality_critic_review_tool,
    self_repair_plan_tool,
    setup_plan_tool,
    setup_status_tool,
    task_planner_plan_tool,
    trust_rules_list_tool,
    trust_rules_remove_tool,
    trust_rules_set_tool,
)
from jarvis.tools.app_connectors import (
    app_connector_capabilities_tool,
    app_connector_launch_tool,
    app_connector_list_tool,
    app_connector_search_tool,
    app_connector_status_tool,
    connector_builder_create_tool,
    connector_builder_inspect_process_tool,
    connector_builder_list_tool,
    connector_builder_teach_macro_tool,
    vscode_open_path_tool,
)
from jarvis.tools.app_control import (
    app_alias_add_tool,
    app_discovery_details_tool,
    app_discovery_list_tool,
    app_discovery_scan_tool,
    app_learn_active_tool,
    app_learn_path_tool,
    app_registry_remove_tool,
    launch_app_tool,
)
from jarvis.tools.backup import backup_create_tool, backup_restore_tool
from jarvis.tools.browser_control import open_url_tool
from jarvis.tools.browser_research import (
    browser_extract_links_tool,
    browser_page_read_tool,
    browser_research_tool,
    browser_search_tool,
)
from jarvis.tools.web_tools import browser_open_search_tool, fact_check_tool, news_summary_tool, research_summary_tool, web_search_tool
from jarvis.tools.web_research import (
    web_freshness_check_tool,
    web_live_smoke_test_tool,
    web_open_search_fallback_tool,
    web_provider_config_status_tool,
    web_provider_status_tool,
    web_rank_sources_tool,
    web_read_page_tool,
    web_research_tool,
    web_searxng_status_tool,
    web_setup_instructions_tool,
)
from jarvis.tools.coding import (
    coding_check_requirements_tool,
    coding_project_info_tool,
    coding_read_logs_tool,
    coding_run_tests_tool,
)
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
from jarvis.tools.memory_tools import list_memories_tool, save_correction_memory_tool, save_memory_tool
from jarvis.tools.notes import create_note_tool, list_notes_tool
from jarvis.tools.phase6 import (
    mode_focus_plan_tool,
    mode_gaming_plan_tool,
    mode_school_plan_tool,
    mode_streaming_plan_tool,
    routines_list_tool,
    routines_preview_tool,
    routines_set_enabled_tool,
    today_next_step_tool,
    today_snapshot_tool,
)
from jarvis.tools.phase7 import (
    future_modes_status_tool,
    plugins_health_tool,
    plugins_list_tool,
    plugins_set_enabled_tool,
    voice_status_tool,
)
from jarvis.tools.screen import (
    screen_active_window_tool,
    screen_explain_visible_error_tool,
    screen_screenshot_request_tool,
    screen_status_tool,
)
from jarvis.tools.responsiveness import (
    gui_active_request_tool,
    gui_cancel_request_tool,
    gui_status_tool,
    model_start_ollama_tool,
    model_status_tool,
    model_warmup_tool,
)
from jarvis.tools.smart_home import (
    smart_home_activate_scene_tool,
    smart_home_check_door_open_tool,
    smart_home_check_window_open_tool,
    smart_home_close_cover_tool,
    smart_home_disable_tool,
    smart_home_disarm_alarm_tool,
    smart_home_discover_tool,
    smart_home_get_device_status_tool,
    smart_home_get_sensor_value_tool,
    smart_home_get_temperature_tool,
    smart_home_list_devices_tool,
    smart_home_list_scenes_tool,
    smart_home_media_pause_tool,
    smart_home_media_play_tool,
    smart_home_media_set_volume_tool,
    smart_home_open_cover_tool,
    smart_home_room_status_tool,
    smart_home_scene_plan_tool,
    smart_home_set_scene_mapping_tool,
    smart_home_set_brightness_tool,
    smart_home_set_color_temperature_tool,
    smart_home_set_color_tool,
    smart_home_set_hvac_mode_tool,
    smart_home_set_temperature_tool,
    smart_home_status_tool,
    smart_home_stop_cover_tool,
    smart_home_toggle_light_tool,
    smart_home_toggle_switch_tool,
    smart_home_toggle_fan_tool,
    smart_home_trigger_automation_tool,
    smart_home_turn_off_light_tool,
    smart_home_turn_off_switch_tool,
    smart_home_turn_on_light_tool,
    smart_home_turn_on_switch_tool,
    smart_home_turn_off_fan_tool,
    smart_home_turn_on_fan_tool,
    smart_home_unlock_lock_tool,
)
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
    registry.register(
        ToolSpec(
            name="memory.save",
            description="Save a local structured memory through the Action Broker.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=save_memory_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="memory.list",
            description="List local structured memories.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=list_memories_tool,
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
            name="android.queue",
            description="Read queued Android delivery items.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=android_queue_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="android.retry_queue",
            description="Retry queued Android delivery items through configured bridges.",
            risk=RiskLevel.MEDIUM_RISK,
            required_mode=PermissionMode.CONTROL,
            handler=android_retry_queue_tool,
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
    for name, description, handler in [
        ("app.discovery.scan", "Scan safe Windows application sources without launching apps.", app_discovery_scan_tool),
        ("app.discovery.list", "List universal application registry entries.", app_discovery_list_tool),
        ("app.discovery.details", "Read details for matching application registry entries.", app_discovery_details_tool),
    ]:
        registry.register(
            ToolSpec(name=name, description=description, risk=RiskLevel.READ_ONLY, required_mode=PermissionMode.SAFE, handler=handler)
        )
    registry.register(
        ToolSpec(
            name="app.learn.active",
            description="Learn the currently active application without launching it.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=app_learn_active_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="app.learn.path",
            description="Teach a user-selected application path after visible confirmation.",
            risk=RiskLevel.MEDIUM_RISK,
            required_mode=PermissionMode.CONTROL,
            handler=app_learn_path_tool,
        )
    )
    for name, description, handler in [
        ("app.alias.add", "Add an approved alias to an application registry entry.", app_alias_add_tool),
        ("app.registry.remove", "Remove an application registry entry.", app_registry_remove_tool),
    ]:
        registry.register(
            ToolSpec(name=name, description=description, risk=RiskLevel.LOW_RISK, required_mode=PermissionMode.ASSIST, handler=handler)
        )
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
            name="app_connector.search",
            description="Prepare a connector search/open fallback without claiming playback.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=app_connector_search_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="app_connector.capabilities",
            description="List connector capabilities and limitations.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=app_connector_capabilities_tool,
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


def register_phase5_tools(registry: ToolRegistry) -> None:
    read_only_tools = [
        ("screen.status", "Read honest screen capability status.", screen_status_tool),
        ("screen.active_window", "Read the active window title when available.", screen_active_window_tool),
        ("screen.explain_visible_error", "Report whether visible-error explanation is configured.", screen_explain_visible_error_tool),
        ("browser.search", "Search via configured SearXNG only.", browser_search_tool),
        ("browser.page_read", "Read text from an explicit http/https page URL.", browser_page_read_tool),
        ("browser.extract_links", "Extract links from an explicit http/https page URL.", browser_extract_links_tool),
        ("browser.research", "Collect search results through configured SearXNG.", browser_research_tool),
        ("web.search", "Search current information through SearXNG or an honest browser fallback.", web_search_tool),
        ("web.research", "Run source-based research through configured SearXNG and safe public page reads.", web_research_tool),
        ("web.read_page", "Read an explicit public http/https page with SSRF protection.", web_read_page_tool),
        ("web.rank_sources", "Rank supplied sources without fetching them.", web_rank_sources_tool),
        ("web.freshness_check", "Detect freshness requirements and report known source dates.", web_freshness_check_tool),
        ("web.provider_status", "Probe the configured web research provider.", web_provider_status_tool),
        ("web.searxng_status", "Probe the configured SearXNG endpoint.", web_searxng_status_tool),
        ("web.live_smoke_test", "Run an explicit live SearXNG and research smoke test.", web_live_smoke_test_tool),
        ("web.setup_instructions", "Show SearXNG setup instructions without changing the system.", web_setup_instructions_tool),
        ("web.setup_searxng_help", "Show safe local SearXNG setup help.", web_setup_instructions_tool),
        ("web.check_searxng", "Probe the configured SearXNG endpoint.", web_searxng_status_tool),
        ("web.live_research_verify", "Verify live research with real public sources and citations.", web_live_smoke_test_tool),
        ("web.provider_config_status", "Read provider configuration status without a network probe.", web_provider_config_status_tool),
        ("news.summary", "Collect and summarize current news only from returned search results.", news_summary_tool),
        ("fact_check", "Collect current sources for a fact check without inventing a verdict.", fact_check_tool),
        ("research.summary", "Collect current research sources through configured search.", research_summary_tool),
        ("coding.project_info", "Read local project metadata.", coding_project_info_tool),
        ("coding.read_logs", "Read recent local Jarvis JSONL logs.", coding_read_logs_tool),
        ("coding.check_requirements", "Run pip check for the current environment.", coding_check_requirements_tool),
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

    registry.register(
        ToolSpec(
            name="screen.screenshot_request",
            description="Request a screenshot capability check; screenshot capture is not silent.",
            risk=RiskLevel.MEDIUM_RISK,
            required_mode=PermissionMode.CONTROL,
            handler=screen_screenshot_request_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="browser.open_search",
            description="Open an explicit search query in the default browser.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=browser_open_search_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="web.open_search_fallback",
            description="Explicitly open a visible browser search without claiming research.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=web_open_search_fallback_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="coding.run_tests",
            description="Run pytest on a project-local target after confirmation.",
            risk=RiskLevel.MEDIUM_RISK,
            required_mode=PermissionMode.CONTROL,
            handler=coding_run_tests_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="backup.create",
            description="Create a file/folder backup through the safe file manager.",
            risk=RiskLevel.MEDIUM_RISK,
            required_mode=PermissionMode.CONTROL,
            handler=backup_create_tool,
        )
    )
    registry.register(
        ToolSpec(
            name="backup.restore",
            description="Restore a file backup through the safe file manager.",
            risk=RiskLevel.MEDIUM_RISK,
            required_mode=PermissionMode.CONTROL,
            handler=backup_restore_tool,
        )
    )


def register_phase6_tools(registry: ToolRegistry) -> None:
    read_only_tools = [
        ("mode.gaming.plan", "Prepare a visible gaming mode plan.", mode_gaming_plan_tool),
        ("mode.streaming.plan", "Prepare a visible streaming mode plan.", mode_streaming_plan_tool),
        ("mode.focus.plan", "Prepare a visible focus mode plan.", mode_focus_plan_tool),
        ("mode.school.plan", "Prepare a visible school mode plan.", mode_school_plan_tool),
        ("routines.list", "List visible routines.", routines_list_tool),
        ("routines.preview", "Preview a routine without running it.", routines_preview_tool),
        ("today.snapshot", "Assemble a local Today Center snapshot.", today_snapshot_tool),
        ("today.next_step", "Prepare the next suggested brokered step.", today_next_step_tool),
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
    registry.register(
        ToolSpec(
            name="routines.set_enabled",
            description="Enable or disable a visible local routine.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=routines_set_enabled_tool,
        )
    )


def register_phase7_tools(registry: ToolRegistry) -> None:
    read_only_tools = [
        ("voice.status", "Read detailed voice/STT/TTS/wake-word status.", voice_status_tool),
        ("plugins.list", "List plugin manifests and enabled state without loading code.", plugins_list_tool),
        ("plugins.health", "Read plugin manifest health.", plugins_health_tool),
        ("future_modes.status", "Read disabled/future mode statuses.", future_modes_status_tool),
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
    registry.register(
        ToolSpec(
            name="plugins.set_enabled",
            description="Enable or disable a manifest-only plugin.",
            risk=RiskLevel.LOW_RISK,
            required_mode=PermissionMode.ASSIST,
            handler=plugins_set_enabled_tool,
        )
    )


def register_advanced_pack_tools(registry: ToolRegistry) -> None:
    read_only_tools = [
        ("trust_rules.list", "List visible local Trust Rules.", trust_rules_list_tool),
        ("autopilot.status", "Read Autopilot and Privacy Mode status.", autopilot_status_tool),
        ("action_firewall.evaluate", "Evaluate a proposed action without executing it.", action_firewall_evaluate_tool),
        ("goals.list", "List local goals.", goals_list_tool),
        ("task_planner.plan", "Prepare a visible brokered task plan.", task_planner_plan_tool),
        ("next_best_step.suggest", "Suggest a visible next brokered step.", next_best_step_tool),
        ("quality_critic.review", "Review real recent action results.", quality_critic_review_tool),
        ("brain.dashboard", "Read health, Autopilot, goals, quality, and next-step status.", brain_dashboard_tool),
        ("setup.status", "Detect local setup components and configuration.", setup_status_tool),
        ("setup.plan", "Prepare setup commands/instructions without running them.", setup_plan_tool),
        ("self_repair.plan", "Diagnose missing components and prepare a non-executing repair plan.", self_repair_plan_tool),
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
        ("trust_rules.set", "Set an always_allow/always_ask/never_allow rule.", trust_rules_set_tool),
        ("trust_rules.remove", "Remove a Trust Rule.", trust_rules_remove_tool),
        ("privacy_mode.set", "Enable or disable Privacy Mode.", privacy_mode_set_tool),
        ("autopilot.set_enabled", "Enable or disable Autopilot.", autopilot_set_enabled_tool),
        ("autopilot.execute", "Run a target tool through Autopilot, Action Firewall, and Action Broker.", autopilot_execute_tool),
        ("goals.create", "Create a local goal.", goals_create_tool),
        ("goals.set_status", "Update a local goal status.", goals_set_status_tool),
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


def register_responsiveness_tools(registry: ToolRegistry) -> None:
    read_only_tools = [
        ("model.status", "Read cached Ollama server and model warmup status.", model_status_tool),
        ("gui.status", "Read cached GUI responsiveness state.", gui_status_tool),
        ("gui.active_request", "Read the active GUI chat request state.", gui_active_request_tool),
        ("gui.cancel_request", "Cancel GUI waiting and ignore a late worker result.", gui_cancel_request_tool),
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
    for name, description, handler in [
        ("model.start_ollama", "Schedule local-only Ollama startup in the background.", model_start_ollama_tool),
        ("model.warmup", "Schedule installed fast/chat model warmup in the background.", model_warmup_tool),
    ]:
        registry.register(
            ToolSpec(
                name=name,
                description=description,
                risk=RiskLevel.LOW_RISK,
                required_mode=PermissionMode.ASSIST,
                handler=handler,
            )
        )


def register_smart_home_tools(registry: ToolRegistry) -> None:
    read_only_tools = [
        ("smart_home.status", "Read honest Home Assistant and Smart Home status.", smart_home_status_tool),
        ("smart_home.list_devices", "List locally registered smart home entities.", smart_home_list_devices_tool),
        ("smart_home.list_scenes", "List Jarvis Smart Scene mappings.", smart_home_list_scenes_tool),
        ("smart_home.get_device_status", "Read a configured smart home entity state.", smart_home_get_device_status_tool),
        ("smart_home.get_room_status", "Read configured states for a room.", smart_home_room_status_tool),
        ("smart_home.get_temperature", "Read a configured temperature sensor.", smart_home_get_temperature_tool),
        ("smart_home.get_sensor_value", "Read a configured sensor.", smart_home_get_sensor_value_tool),
        ("smart_home.check_window_open", "Read a configured window sensor.", smart_home_check_window_open_tool),
        ("smart_home.check_door_open", "Read a configured door sensor.", smart_home_check_door_open_tool),
        ("smart_home.scene_plan", "Prepare a visible cross-device Smart Scene plan.", smart_home_scene_plan_tool),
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
        ("smart_home.discover", "Discover Home Assistant REST state entities into the local registry.", smart_home_discover_tool),
        ("smart_home.disable", "Disable optional Smart Home support.", smart_home_disable_tool),
        ("smart_home.turn_on_light", "Turn on a resolved light and verify its state.", smart_home_turn_on_light_tool),
        ("smart_home.turn_off_light", "Turn off a resolved light and verify its state.", smart_home_turn_off_light_tool),
        ("smart_home.toggle_light", "Toggle a resolved light and verify its state.", smart_home_toggle_light_tool),
        ("smart_home.set_brightness", "Set light brightness and verify the light state.", smart_home_set_brightness_tool),
        ("smart_home.set_color", "Set a supported light color.", smart_home_set_color_tool),
        ("smart_home.set_color_temperature", "Set a supported light color temperature.", smart_home_set_color_temperature_tool),
        ("smart_home.activate_scene", "Activate a resolved Home Assistant scene.", smart_home_activate_scene_tool),
        ("smart_home.set_scene_mapping", "Create or update a visible local Jarvis Smart Scene mapping.", smart_home_set_scene_mapping_tool),
        ("smart_home.media_play", "Start configured Home Assistant media playback.", smart_home_media_play_tool),
        ("smart_home.media_pause", "Pause configured Home Assistant media playback.", smart_home_media_pause_tool),
        ("smart_home.media_set_volume", "Set configured Home Assistant media volume.", smart_home_media_set_volume_tool),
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
        ("smart_home.turn_on_switch", "Turn on a resolved switch after confirmation.", smart_home_turn_on_switch_tool),
        ("smart_home.turn_off_switch", "Turn off a resolved switch after confirmation.", smart_home_turn_off_switch_tool),
        ("smart_home.toggle_switch", "Toggle a resolved switch after confirmation.", smart_home_toggle_switch_tool),
        ("smart_home.set_temperature", "Set a climate target after confirmation.", smart_home_set_temperature_tool),
        ("smart_home.set_hvac_mode", "Set HVAC mode after confirmation.", smart_home_set_hvac_mode_tool),
        ("smart_home.open_cover", "Open a cover after confirmation.", smart_home_open_cover_tool),
        ("smart_home.close_cover", "Close a cover after confirmation.", smart_home_close_cover_tool),
        ("smart_home.stop_cover", "Stop a cover after confirmation.", smart_home_stop_cover_tool),
        ("smart_home.turn_on_fan", "Turn on a fan after confirmation.", smart_home_turn_on_fan_tool),
        ("smart_home.turn_off_fan", "Turn off a fan after confirmation.", smart_home_turn_off_fan_tool),
        ("smart_home.toggle_fan", "Toggle a fan after confirmation.", smart_home_toggle_fan_tool),
        ("smart_home.trigger_automation", "Trigger a configured Home Assistant automation after confirmation.", smart_home_trigger_automation_tool),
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
        ("smart_home.unlock_lock", "Unlock a configured lock only after high-risk safety gates.", smart_home_unlock_lock_tool),
        ("smart_home.disarm_alarm", "Disarm a configured alarm only after high-risk safety gates.", smart_home_disarm_alarm_tool),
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


def register_windows_runtime_tools(registry: ToolRegistry) -> None:
    from jarvis.tools.windows_runtime import (
        runtime_status_tool,
        runtime_start_tool,
        runtime_stop_tool,
        runtime_restart_tool,
        runtime_logs_tool,
        runtime_autostart_status_tool,
        runtime_enable_autostart_tool,
        runtime_disable_autostart_tool,
        runtime_package_status_tool,
        runtime_tray_status_tool,
        runtime_open_logs_tool,
        runtime_open_gui_tool,
        runtime_open_tray_tool,
        runtime_diagnostics_tool,
    )
    registry.register(ToolSpec("runtime.status", "Collect read-only runtime status.", RiskLevel.READ_ONLY, PermissionMode.SAFE, runtime_status_tool))
    registry.register(ToolSpec("runtime.start", "Start backend server.", RiskLevel.MEDIUM_RISK, PermissionMode.CONTROL, runtime_start_tool))
    registry.register(ToolSpec("runtime.stop", "Stop backend server.", RiskLevel.MEDIUM_RISK, PermissionMode.CONTROL, runtime_stop_tool))
    registry.register(ToolSpec("runtime.restart", "Restart backend server.", RiskLevel.MEDIUM_RISK, PermissionMode.CONTROL, runtime_restart_tool))
    registry.register(ToolSpec("runtime.logs", "Get path to runtime logs.", RiskLevel.READ_ONLY, PermissionMode.SAFE, runtime_logs_tool))
    registry.register(ToolSpec("runtime.autostart_status", "Read autostart enablement.", RiskLevel.READ_ONLY, PermissionMode.SAFE, runtime_autostart_status_tool))
    registry.register(ToolSpec("runtime.enable_autostart", "Enable autostart shortcut.", RiskLevel.MEDIUM_RISK, PermissionMode.CONTROL, runtime_enable_autostart_tool))
    registry.register(ToolSpec("runtime.disable_autostart", "Disable autostart shortcut.", RiskLevel.MEDIUM_RISK, PermissionMode.CONTROL, runtime_disable_autostart_tool))
    registry.register(ToolSpec("runtime.package_status", "Read packaging status.", RiskLevel.READ_ONLY, PermissionMode.SAFE, runtime_package_status_tool))
    registry.register(ToolSpec("runtime.tray_status", "Read tray icon status.", RiskLevel.READ_ONLY, PermissionMode.SAFE, runtime_tray_status_tool))
    registry.register(ToolSpec("runtime.open_logs", "Open runtime logs folder.", RiskLevel.READ_ONLY, PermissionMode.SAFE, runtime_open_logs_tool))
    registry.register(ToolSpec("runtime.open_gui", "Restore GUI window.", RiskLevel.READ_ONLY, PermissionMode.SAFE, runtime_open_gui_tool))
    registry.register(ToolSpec("runtime.open_tray", "Read tray integration state.", RiskLevel.READ_ONLY, PermissionMode.SAFE, runtime_open_tray_tool))
    registry.register(ToolSpec("runtime.diagnostics", "Run runtime diagnostics.", RiskLevel.READ_ONLY, PermissionMode.SAFE, runtime_diagnostics_tool))
