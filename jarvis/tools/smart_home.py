from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ActionStatus, ToolExecution
from jarvis.backend.tool_registry import ToolContext


def _service(context: ToolContext) -> Any:
    if context.smart_home is None:
        raise RuntimeError("Smart Home connector is not available.")
    return context.smart_home


def _to_execution(result: dict[str, Any]) -> ToolExecution:
    status = str(result.get("status", "ERROR"))
    message = str(result.get("message", "Smart home action returned no message."))
    data = result.get("data", {})
    clean_data = data if isinstance(data, dict) else {"value": data}
    verification = {"verified": bool(result.get("verified", False)), "smart_home_status": status}
    if status in {"WORKING", "PARTIAL"}:
        return ToolExecution.success(message, data=clean_data, verification=verification)
    if status in {"DISABLED", "NOT_CONFIGURED"}:
        return ToolExecution.not_configured(message, data={**clean_data, "smart_home_status": status})
    if status == "NEEDS_CONFIRMATION" or bool(result.get("requires_confirmation")):
        return ToolExecution.needs_confirmation(
            message,
            str(result.get("required_confirmation", "popup")),
            data=clean_data,
        )
    if status in {"BLOCKED", "CLARIFICATION_NEEDED"}:
        return ToolExecution(status=ActionStatus.BLOCKED, message=message, data=clean_data, verification=verification)
    return ToolExecution.error(message, data={**clean_data, "smart_home_status": status})


def smart_home_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        result = _service(context).status()
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success("Smart Home status loaded.", data=result, verification={"verified": True})


def smart_home_discover_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        return _to_execution(_service(context).discover_entities())
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))


def smart_home_list_devices_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        return _to_execution(_service(context).list_devices())
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))


def smart_home_list_scenes_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        return _to_execution(_service(context).list_scenes())
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))


def smart_home_room_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        return _to_execution(_service(context).get_room_status(str(args.get("room", ""))))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))


def smart_home_scene_plan_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        return _to_execution(_service(context).scene_plan(str(args.get("scene", ""))))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))


def smart_home_set_scene_mapping_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    scene = args.get("scene", {})
    if not isinstance(scene, dict):
        return ToolExecution.error("scene must be an object.")
    try:
        return _to_execution(_service(context).set_scene_mapping(str(args.get("name", "")), scene))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))


def smart_home_disable_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        config = _service(context).config_store.update(enabled=False)
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success("Smart Home disabled.", data={"enabled": config["enabled"]}, verification={"verified": True})


def _action(name: str, args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        result = _service(context).execute(
            name,
            args,
            confirmed=bool(args.get("__confirmed", False)),
            confirmation_kind=args.get("__confirmation_kind"),
        )
    except (RuntimeError, TypeError, ValueError) as exc:
        return ToolExecution.error(str(exc))
    return _to_execution(result)


def smart_home_get_device_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("get_device_status", args, context)


def smart_home_get_temperature_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("get_temperature", args, context)


def smart_home_get_sensor_value_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("get_sensor_value", args, context)


def smart_home_check_window_open_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("check_window_open", args, context)


def smart_home_check_door_open_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("check_door_open", args, context)


def smart_home_turn_on_light_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("turn_on_light", args, context)


def smart_home_turn_off_light_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("turn_off_light", args, context)


def smart_home_toggle_light_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("toggle_light", args, context)


def smart_home_set_brightness_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("set_brightness", args, context)


def smart_home_set_color_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("set_color", args, context)


def smart_home_set_color_temperature_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("set_color_temperature", args, context)


def smart_home_activate_scene_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("activate_scene", args, context)


def smart_home_turn_on_switch_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("turn_on_switch", args, context)


def smart_home_turn_off_switch_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("turn_off_switch", args, context)


def smart_home_toggle_switch_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("toggle_switch", args, context)


def smart_home_set_temperature_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("set_temperature", args, context)


def smart_home_set_hvac_mode_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("set_hvac_mode", args, context)


def smart_home_open_cover_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("open_cover", args, context)


def smart_home_close_cover_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("close_cover", args, context)


def smart_home_stop_cover_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("stop_cover", args, context)


def smart_home_unlock_lock_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("unlock_lock", args, context)


def smart_home_disarm_alarm_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("disarm_alarm", args, context)


def smart_home_turn_on_fan_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("turn_on_fan", args, context)


def smart_home_turn_off_fan_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("turn_off_fan", args, context)


def smart_home_toggle_fan_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("toggle_fan", args, context)


def smart_home_trigger_automation_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("trigger_automation", args, context)


def smart_home_media_play_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("media_play", args, context)


def smart_home_media_pause_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("media_pause", args, context)


def smart_home_media_set_volume_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return _action("media_set_volume", args, context)
