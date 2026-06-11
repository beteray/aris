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

