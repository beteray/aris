from __future__ import annotations

import platform
from typing import Any

import psutil

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext


def collect_system_status() -> dict[str, Any]:
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    battery = psutil.sensors_battery()
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu_percent": psutil.cpu_percent(interval=0.1),
        "memory": {
            "total": memory.total,
            "available": memory.available,
            "percent": memory.percent,
        },
        "disk_root": {
            "total": disk.total,
            "free": disk.free,
            "percent": disk.percent,
        },
        "battery": None
        if battery is None
        else {
            "percent": battery.percent,
            "plugged": battery.power_plugged,
        },
    }


def system_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    status = collect_system_status()
    context.logger.tool({"tool": "system.status", "event": "collected", "cpu_percent": status["cpu_percent"]})
    return ToolExecution.success(
        "System status collected.",
        data=status,
        verification={"verified": True, "source": "psutil"},
    )
