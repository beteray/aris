from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    PARTIAL = "PARTIAL"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    UNSUPPORTED = "UNSUPPORTED"


class JobEventType(str, Enum):
    CREATED = "job.created"
    STARTED = "job.started"
    STEP_STARTED = "job.step.started"
    STEP_COMPLETED = "job.step.completed"
    PROGRESS = "job.progress"
    NEEDS_CONFIRMATION = "job.needs_confirmation"
    COMPLETED = "job.completed"
    FAILED = "job.failed"
    CANCELLED = "job.cancelled"


TERMINAL_JOB_STATUSES = {
    JobStatus.COMPLETED,
    JobStatus.FAILED,
    JobStatus.CANCELLED,
    JobStatus.PARTIAL,
    JobStatus.NOT_CONFIGURED,
    JobStatus.UNSUPPORTED,
}


@dataclass
class JobEvent:
    event_type: JobEventType
    message: str
    timestamp: str = field(default_factory=utc_now)
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.event_type.value,
            "message": self.message,
            "timestamp": self.timestamp,
            "data": self.data,
        }


@dataclass
class JobStep:
    id: str
    title: str
    status: JobStatus = JobStatus.QUEUED
    progress: int = 0
    started_at: str | None = None
    completed_at: str | None = None
    result_status: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "status": self.status.value,
            "progress": self.progress,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "result_status": self.result_status,
        }


@dataclass
class Job:
    id: str
    title: str
    command: str | None
    source: str
    status: JobStatus = JobStatus.QUEUED
    progress: int = 0
    current_step: str | None = None
    steps: list[JobStep] = field(default_factory=list)
    events: list[JobEvent] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)
    completed_at: str | None = None
    result_status: str | None = None
    result_message: str | None = None
    result: dict[str, Any] | None = None
    error: str | None = None
    pending_action_id: str | None = None
    cancellation_requested: bool = False

    @property
    def cancellable(self) -> bool:
        return self.status in {JobStatus.QUEUED, JobStatus.RUNNING}

    def to_dict(self, *, include_events: bool = True) -> dict[str, Any]:
        payload = {
            "id": self.id,
            "title": self.title,
            "command": self.command,
            "source": self.source,
            "status": self.status.value,
            "progress": self.progress,
            "current_step": self.current_step,
            "steps": [step.to_dict() for step in self.steps],
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at,
            "result_status": self.result_status,
            "result_message": self.result_message,
            "result": self.result,
            "error": self.error,
            "pending_action_id": self.pending_action_id,
            "cancellation_requested": self.cancellation_requested,
            "cancellable": self.cancellable,
        }
        if include_events:
            payload["events"] = [event.to_dict() for event in self.events]
        return payload
