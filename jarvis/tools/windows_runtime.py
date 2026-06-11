from __future__ import annotations

from typing import Any
from jarvis.backend.action_types import ToolExecution, ActionStatus
from jarvis.backend.tool_registry import ToolContext
from jarvis.backend import windows_runtime


def runtime_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    status = windows_runtime.runtime_status()
    msg = (
        f"Runtime status: Backend running: {status['backend_running']} (PID: {status['backend_pid']}), "
        f"GUI running: {status['gui_running']} (PID: {status['gui_pid']}), "
        f"Autostart enabled: {status['autostart_enabled']}."
    )
    context.logger.tool({"tool": "runtime.status", "event": "status_checked"})
    return ToolExecution.success(msg, data=status)


def runtime_start_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    res = windows_runtime.start_backend()
    context.logger.tool({"tool": "runtime.start", "event": "start_attempted", "result": res["status"]})
    if res["status"] == "OK":
        return ToolExecution.success(res["message"], data=res)
    return ToolExecution.error(res["message"], data=res)


def runtime_stop_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    res = windows_runtime.stop_backend()
    context.logger.tool({"tool": "runtime.stop", "event": "stop_attempted", "result": res["status"]})
    if res["status"] == "OK":
        return ToolExecution.success(res["message"], data=res)
    return ToolExecution.error(res["message"], data=res)


def runtime_restart_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    res = windows_runtime.restart_backend()
    context.logger.tool({"tool": "runtime.restart", "event": "restart_attempted", "result": res["status"]})
    if res["status"] == "OK":
        return ToolExecution.success(res["message"], data=res)
    return ToolExecution.error(res["message"], data=res)


def runtime_logs_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    status = windows_runtime.runtime_status()
    msg = f"Ścieżka do logów runtime: {status['log_path']}"
    return ToolExecution.success(msg, data={"log_path": status["log_path"]})


def runtime_autostart_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    enabled = windows_runtime.autostart_status()
    msg = "Autostart jest włączony (skrót w folderze startowym)." if enabled else "Autostart jest wyłączony."
    return ToolExecution.success(msg, data={"autostart_enabled": enabled})


def runtime_enable_autostart_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    res = windows_runtime.enable_autostart()
    context.logger.tool({"tool": "runtime.enable_autostart", "event": "enable_attempted", "result": res["status"]})
    if res["status"] == "OK":
        return ToolExecution.success(res["message"], data=res)
    return ToolExecution.error(res["message"], data=res)


def runtime_disable_autostart_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    res = windows_runtime.disable_autostart()
    context.logger.tool({"tool": "runtime.disable_autostart", "event": "disable_attempted", "result": res["status"]})
    if res["status"] == "OK":
        return ToolExecution.success(res["message"], data=res)
    return ToolExecution.error(res["message"], data=res)


def runtime_package_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    res = windows_runtime.package_status()
    return ToolExecution(
        status=ActionStatus.PARTIAL,
        message=res["message"],
        data=res
    )


def runtime_tray_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    result = windows_runtime.tray_status()
    status = ActionStatus.PARTIAL if result["status"] == "PARTIAL" else ActionStatus.NOT_CONFIGURED
    return ToolExecution(status=status, message=result["message"], data=result)


def runtime_open_logs_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    res = windows_runtime.open_logs_folder()
    if res["status"] == "OK":
        return ToolExecution.success(res["message"], data=res)
    if res["status"] == "NOT_CONFIGURED":
        return ToolExecution.not_configured(res["message"], data=res)
    return ToolExecution.error(res["message"], data=res)


def runtime_open_gui_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    gui = windows_runtime.find_gui_process()
    if gui:
        return ToolExecution(
            status=ActionStatus.PARTIAL,
            message="A.R.I.S. GUI is running, but this capability cannot safely focus another process window.",
            data={"gui_running": True, "gui_pid": gui.pid, "window_focused": False},
        )
    return ToolExecution.not_configured(
        "A.R.I.S. GUI is not running. Start it with scripts\\start_aris.cmd.",
        data={"gui_running": False, "gui_pid": None, "window_focused": False},
    )


def runtime_open_tray_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    result = windows_runtime.tray_status()
    status = ActionStatus.PARTIAL if result["status"] == "PARTIAL" else ActionStatus.NOT_CONFIGURED
    return ToolExecution(
        status=status,
        message=f"{result['message']} Windows does not provide a safe command to open the notification-area popup.",
        data={**result, "tray_opened": False},
    )


def runtime_diagnostics_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    status = windows_runtime.runtime_status()
    msg = (
        f"Runtime Diagnostics: Backend is {'running' if status['backend_running'] else 'stopped'} "
        f"(PID: {status['backend_pid']}), GUI is {'running' if status['gui_running'] else 'stopped'} "
        f"(PID: {status['gui_pid']})."
    )
    return ToolExecution.success(msg, data=status)
