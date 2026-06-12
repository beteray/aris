from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.status import FeatureStatus
from jarvis.backend.tool_registry import ToolContext


VOICE_MODES = ["SHORT", "NORMAL", "DETAILED", "SILENT"]


def voice_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    input_check = context.voice_input.health_check().to_dict() if context.voice_input is not None else None
    output_check = context.voice_output.health_check().to_dict() if context.voice_output is not None else None
    data = {
        "stt": input_check or {"status": FeatureStatus.NOT_CONFIGURED.value},
        "tts": output_check or {"status": FeatureStatus.NOT_CONFIGURED.value},
        "audio_devices": {
            "status": FeatureStatus.NOT_CONFIGURED.value,
            "message": "Audio device enumeration is not configured.",
        },
        "voice_modes": VOICE_MODES,
        "current_voice_mode": "NORMAL",
        "interruption_handler": {
            "status": FeatureStatus.PARTIAL.value,
            "message": "Text emergency-stop routing exists; live audio interruption is not configured.",
        },
        "wake_word": {
            "status": FeatureStatus.NOT_CONFIGURED.value,
            "message": "Wake word is not configured.",
        },
    }
    return ToolExecution.success(
        "Voice status loaded.",
        data=data,
        verification={"verified": True, "wake_word_status": FeatureStatus.NOT_CONFIGURED.value},
    )


def plugins_list_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.plugin_manager is None:
        return ToolExecution.not_configured("Plugin manager is not available.")
    plugins = [
        {
            **plugin.to_dict(),
            "capability_status": FeatureStatus.PARTIAL.value if plugin.enabled else FeatureStatus.DISABLED.value,
            "code_loaded": False,
            "state_source": "manifest_plus_data_plugins_json",
        }
        for plugin in context.plugin_manager.list_plugins()
    ]
    return ToolExecution.success(
        "Plugins listed.",
        data={"plugins": plugins, "code_loaded": False, "capability_status": FeatureStatus.PARTIAL.value},
        verification={"verified": True, "count": len(plugins)},
    )


def plugins_set_enabled_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.plugin_manager is None:
        return ToolExecution.not_configured("Plugin manager is not available.")
    name = str(args.get("name", "")).strip()
    if not name:
        return ToolExecution.error("Missing required argument: name")
    enabled = bool(args.get("enabled", False))
    try:
        plugin = context.plugin_manager.set_enabled(name, enabled)
    except ValueError as exc:
        return ToolExecution.error(str(exc))
    return ToolExecution.success(
        "Plugin enabled state updated.",
        data={
            "plugin": plugin.to_dict(),
            "code_loaded": False,
            "capability_status": FeatureStatus.PARTIAL.value if enabled else FeatureStatus.DISABLED.value,
        },
        verification={"verified": True, "enabled": enabled},
    )


def plugins_health_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.plugin_manager is None or context.tool_registry is None:
        return ToolExecution.not_configured("Plugin manager or tool registry is not available.")
    checks = [check.to_dict() for check in context.plugin_manager.health_checks(context.tool_registry)]
    return ToolExecution.success(
        "Plugin health loaded.",
        data={"checks": checks, "code_loaded": False},
        verification={"verified": True, "count": len(checks)},
    )


def future_modes_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    data = {
        "cloud_boost": {
            "status": FeatureStatus.DISABLED.value,
            "message": "Cloud boost is disabled and not configured automatically.",
        },
        "experimental_shell_mode": {
            "status": FeatureStatus.DISABLED.value,
            "message": "Experimental shell mode is disabled; no shell mode is enabled automatically.",
        },
    }
    return ToolExecution.success(
        "Future mode statuses loaded.",
        data=data,
        verification={"verified": True, "shell_mode_enabled": False, "cloud_boost_enabled": False},
    )
