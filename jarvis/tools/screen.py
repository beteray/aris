from __future__ import annotations

import ctypes
import platform
from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.status import FeatureStatus
from jarvis.backend.tool_registry import ToolContext


def _active_window() -> dict[str, Any]:
    if not platform.system().lower().startswith("windows"):
        return {
            "status": FeatureStatus.NOT_CONFIGURED.value,
            "platform": platform.system(),
            "title": "",
            "reason": "Active-window inspection is only implemented for Windows.",
        }
    try:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return {
                "status": FeatureStatus.PARTIAL.value,
                "platform": platform.system(),
                "hwnd": 0,
                "title": "",
                "reason": "No foreground window handle was returned.",
            }
        length = user32.GetWindowTextLengthW(hwnd)
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        return {
            "status": FeatureStatus.WORKING.value if buffer.value else FeatureStatus.PARTIAL.value,
            "platform": platform.system(),
            "hwnd": int(hwnd),
            "title": buffer.value,
            "reason": "Foreground window title read through Win32 API.",
        }
    except Exception as exc:
        return {
            "status": FeatureStatus.ERROR.value,
            "platform": platform.system(),
            "title": "",
            "reason": str(exc),
        }


def screen_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    active = _active_window()
    data = {
        "screen_tools": FeatureStatus.PARTIAL.value,
        "active_window": active,
        "screenshot_capture": FeatureStatus.NOT_CONFIGURED.value,
        "ocr_or_vision": FeatureStatus.NOT_CONFIGURED.value,
        "limitations": [
            "Screenshots require broker confirmation and are not captured silently.",
            "OCR/vision-based screen explanation is not configured in Phase 5.",
        ],
    }
    return ToolExecution.success(
        "Screen status loaded.",
        data=data,
        verification={"verified": True, "capability_status": FeatureStatus.PARTIAL.value},
    )


def screen_active_window_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    active = _active_window()
    if active["status"] == FeatureStatus.NOT_CONFIGURED.value:
        return ToolExecution.not_configured("Active-window inspection is not configured on this platform.", data=active)
    return ToolExecution.success(
        "Active window inspected.",
        data=active,
        verification={"verified": active["status"] in {FeatureStatus.WORKING.value, FeatureStatus.PARTIAL.value}},
    )


def screen_screenshot_request_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    return ToolExecution.not_configured(
        "Screenshot capture is not enabled in Phase 5. The broker confirmation gate is present; no image was captured.",
        data={
            "capability_status": FeatureStatus.NOT_CONFIGURED.value,
            "confirmed": bool(args.get("__confirmed")),
            "confirmation_kind": args.get("__confirmation_kind"),
            "handler_executed": True,
            "screenshot_captured": False,
        },
    )


def screen_explain_visible_error_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    active = _active_window()
    return ToolExecution.not_configured(
        "Vision/OCR screen explanation is not configured. Active-window metadata is returned only.",
        data={
            "capability_status": FeatureStatus.NOT_CONFIGURED.value,
            "active_window": active,
            "screenshot_captured": False,
            "explanation": None,
        },
    )
