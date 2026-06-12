from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ActionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    BLOCKED = "BLOCKED"
    NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"
    ERROR = "ERROR"
    NOT_FOUND = "NOT_FOUND"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    STOPPED = "STOPPED"
    PARTIAL = "PARTIAL"


@dataclass(frozen=True)
class ToolExecution:
    status: ActionStatus
    message: str
    data: dict[str, Any] = field(default_factory=dict)
    reversible: bool = False
    verification: dict[str, Any] = field(default_factory=dict)
    requires_confirmation: bool = False
    required_confirmation: str | None = None

    @classmethod
    def success(
        cls,
        message: str,
        data: dict[str, Any] | None = None,
        reversible: bool = False,
        verification: dict[str, Any] | None = None,
    ) -> "ToolExecution":
        return cls(
            status=ActionStatus.SUCCESS,
            message=message,
            data=data or {},
            reversible=reversible,
            verification=verification or {"verified": True},
        )

    @classmethod
    def error(cls, message: str, data: dict[str, Any] | None = None) -> "ToolExecution":
        return cls(status=ActionStatus.ERROR, message=message, data=data or {})

    @classmethod
    def not_configured(cls, message: str, data: dict[str, Any] | None = None) -> "ToolExecution":
        return cls(status=ActionStatus.NOT_CONFIGURED, message=message, data=data or {})

    @classmethod
    def needs_confirmation(
        cls,
        message: str,
        required_confirmation: str,
        data: dict[str, Any] | None = None,
    ) -> "ToolExecution":
        return cls(
            status=ActionStatus.NEEDS_CONFIRMATION,
            message=message,
            data=data or {},
            requires_confirmation=True,
            required_confirmation=required_confirmation,
        )


@dataclass(frozen=True)
class ActionResult:
    action_id: str
    tool_name: str
    status: ActionStatus
    message: str
    data: dict[str, Any] = field(default_factory=dict)
    verification: dict[str, Any] = field(default_factory=dict)
    reversible: bool = False
    requires_confirmation: bool = False
    required_confirmation: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "tool_name": self.tool_name,
            "status": self.status.value,
            "message": self.message,
            "data": self.data,
            "verification": self.verification,
            "reversible": self.reversible,
            "requires_confirmation": self.requires_confirmation,
            "required_confirmation": self.required_confirmation,
        }
