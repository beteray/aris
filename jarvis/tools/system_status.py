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
    components = context.setup_assistant.status().get("components", {}) if context.setup_assistant is not None else {}
    summary = {
        "ollama": components.get("ollama_server", {}).get("status", "UNKNOWN"),
        "models": components.get("ollama_models", {}).get("status", "UNKNOWN"),
        "voice": _combined_status(components, ["faster_whisper_cli", "piper_tts", "microphone", "output_audio"]),
        "android": components.get("android_bridge", {}).get("status", "UNKNOWN"),
        "smart_home": components.get("smart_home", {}).get("status", "UNKNOWN"),
        "web": components.get("searxng", {}).get("status", "UNKNOWN"),
    }
    message = (
        "System działa. "
        f"Ollama: {summary['ollama']}. Modele: {summary['models']}. "
        f"Głos: {summary['voice']}. Android: {summary['android']}. "
        f"Smart Home: {summary['smart_home']}. Web: {summary['web']}."
    )
    context.logger.tool({"tool": "system.status", "event": "collected", "cpu_percent": status["cpu_percent"]})
    model_runtime = context.model_runtime.status() if context.model_runtime is not None else None
    return ToolExecution.success(
        message,
        data={**status, "runtime_summary": summary, "ai_runtime": model_runtime},
        verification={"verified": True, "source": "psutil"},
    )


def _combined_status(components: dict[str, Any], names: list[str]) -> str:
    statuses = [str(components.get(name, {}).get("status", "NOT_CONFIGURED")) for name in names]
    if statuses and all(status == "WORKING" for status in statuses):
        return "WORKING"
    if any(status in {"WORKING", "PARTIAL"} for status in statuses):
        return "PARTIAL"
    return "NOT_CONFIGURED"
