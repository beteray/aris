from __future__ import annotations

from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext


def _required(value: Any, name: str) -> Any:
    if value is None:
        raise RuntimeError(f"{name} is not available.")
    return value


def model_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        status = _required(context.model_runtime, "Model runtime").status()
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success("Model runtime status loaded from non-blocking cache.", data=status, verification={"cached": True})


def model_start_ollama_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        runtime = _required(context.model_runtime, "Model runtime")
        current = runtime.status()
        if (
            current["ollama_server"]["status"] != "WORKING"
            and not current["ollama_server"]["executable_detected"]
        ):
            return ToolExecution.not_configured(
                "Ollama executable was not found. Install Ollama or add it to PATH.",
                data=current,
            )
        status = runtime.start_background()
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        "Ollama startup check scheduled in the background.",
        data=status,
        verification={"background": True, "blocks_gui": False, "downloads_models": False},
    )


def model_warmup_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        runtime = _required(context.model_runtime, "Model runtime")
        current = runtime.status()
        if (
            current["ollama_server"]["status"] != "WORKING"
            and not current["ollama_server"]["executable_detected"]
        ):
            return ToolExecution.not_configured(
                "Ollama server and executable are unavailable; installed models cannot be warmed.",
                data=current,
            )
        status = runtime.start_background(force=True)
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        "Installed fast/chat model warmup scheduled in the background.",
        data=status,
        verification={"background": True, "blocks_gui": False, "downloads_models": False},
    )


def gui_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        status = _required(context.runtime_activity, "GUI runtime activity").status()
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success("GUI responsiveness status loaded.", data=status, verification={"cached": True})


def gui_active_request_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        status = _required(context.runtime_activity, "GUI runtime activity").status()
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        "Active GUI request status loaded.",
        data={"active_request": status["active_request"], "active_request_state": status["active_request_state"]},
        verification={"cached": True},
    )


def gui_cancel_request_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    try:
        result = _required(context.runtime_activity, "GUI runtime activity").cancel(args.get("request_id"))
    except RuntimeError as exc:
        return ToolExecution.not_configured(str(exc))
    return ToolExecution.success(
        result["message"],
        data=result["data"],
        verification={"wait_cancelled": True, "actual_transport_cancelled": False},
    )
