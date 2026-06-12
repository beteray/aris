from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class CoreStatus(str, Enum):
    OK = "OK"
    FAILED = "FAILED"
    PARTIAL = "PARTIAL"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"
    UNSUPPORTED = "UNSUPPORTED"
    CANCELLED = "CANCELLED"


_STATUS_MAP = {
    "SUCCESS": CoreStatus.OK,
    "COMPLETED": CoreStatus.OK,
    "WORKING": CoreStatus.OK,
    "OK": CoreStatus.OK,
    "STOPPED": CoreStatus.OK,
    "SIMULATED": CoreStatus.OK,
    "ERROR": CoreStatus.FAILED,
    "FAILED": CoreStatus.FAILED,
    "BLOCKED": CoreStatus.FAILED,
    "NOT_FOUND": CoreStatus.FAILED,
    "NO_PENDING_CONFIRMATION": CoreStatus.FAILED,
    "INVALID_PENDING_CONFIRMATION": CoreStatus.FAILED,
    "PARTIAL": CoreStatus.PARTIAL,
    "NOT_CONFIGURED": CoreStatus.NOT_CONFIGURED,
    "DISABLED": CoreStatus.NOT_CONFIGURED,
    "NEEDS_CONFIRMATION": CoreStatus.NEEDS_CONFIRMATION,
    "CLARIFICATION_NEEDED": CoreStatus.NEEDS_CONFIRMATION,
    "UNSUPPORTED": CoreStatus.UNSUPPORTED,
    "COMING_SOON": CoreStatus.UNSUPPORTED,
    "NO_ACTION": CoreStatus.UNSUPPORTED,
    "CANCELLED": CoreStatus.CANCELLED,
    "NOTHING_TO_CANCEL": CoreStatus.CANCELLED,
}


@dataclass(frozen=True)
class CoreResult:
    status: CoreStatus
    message: str
    details: dict[str, Any] = field(default_factory=dict)
    source: str = "aris_core"
    module: str = "core"
    capability_id: str | None = None
    suggested_next_step: str | None = None
    debug: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "status": self.status.value,
            "message": self.message,
            "details": self.details,
            "source": self.source,
            "module": self.module,
            "capability_id": self.capability_id,
            "suggested_next_step": self.suggested_next_step,
        }
        if self.debug is not None:
            payload["debug"] = self.debug
        return payload


def normalize_result(
    raw: dict[str, Any],
    *,
    source: str,
    module: str,
    capability_id: str | None = None,
    include_debug: bool = False,
    suggested_next_step: str | None = None,
) -> CoreResult:
    raw_status = str(raw.get("status", "FAILED")).upper()
    item_statuses = _item_result_statuses(raw)
    if raw_status == "PARTIAL" and len(item_statuses) == 1:
        raw_status = item_statuses[0]
    status = _STATUS_MAP.get(raw_status, CoreStatus.FAILED)
    details: dict[str, Any] = {}
    for key in ["data", "items", "pending_confirmation", "parsed", "performance", "fast_path", "llm_called", "latency_ms"]:
        if key in raw and raw[key] is not None:
            details[key] = raw[key]
    if suggested_next_step is None:
        suggested_next_step = _suggestion(status, raw)
    return CoreResult(
        status=status,
        message=str(raw.get("message", raw_status)),
        details=details,
        source=source,
        module=module,
        capability_id=capability_id,
        suggested_next_step=suggested_next_step,
        debug={"legacy_result": raw, "legacy_status": raw_status} if include_debug else None,
    )


def _suggestion(status: CoreStatus, raw: dict[str, Any]) -> str | None:
    if status == CoreStatus.NEEDS_CONFIRMATION:
        return "Potwierdź oczekującą akcję, używając jej pending_action_id."
    if status == CoreStatus.NOT_CONFIGURED:
        return "Uruchom sprawdzenie konfiguracji: „sprawdź czego brakuje”."
    if status == CoreStatus.FAILED and str(raw.get("status", "")).upper() == "BLOCKED":
        return "Sprawdź wymagany tryb i poziom ryzyka przed ponowieniem."
    return None


def _item_result_statuses(raw: dict[str, Any]) -> list[str]:
    statuses: list[str] = []
    items = raw.get("items")
    if not isinstance(items, list):
        return statuses
    for item in items:
        if not isinstance(item, dict):
            continue
        result = item.get("result")
        if isinstance(result, dict) and result.get("status"):
            statuses.append(str(result["status"]).upper())
    return statuses
