from __future__ import annotations

import threading
import uuid
from typing import Any

from jarvis.core.jobs import Job, JobEvent, JobEventType, JobStatus, JobStep, TERMINAL_JOB_STATUSES, utc_now


_CORE_TO_JOB_STATUS = {
    "OK": JobStatus.COMPLETED,
    "SUCCESS": JobStatus.COMPLETED,
    "COMPLETED": JobStatus.COMPLETED,
    "NEEDS_CONFIRMATION": JobStatus.NEEDS_CONFIRMATION,
    "FAILED": JobStatus.FAILED,
    "ERROR": JobStatus.FAILED,
    "BLOCKED": JobStatus.FAILED,
    "CANCELLED": JobStatus.CANCELLED,
    "NOTHING_TO_CANCEL": JobStatus.CANCELLED,
    "PARTIAL": JobStatus.PARTIAL,
    "NOT_CONFIGURED": JobStatus.NOT_CONFIGURED,
    "UNSUPPORTED": JobStatus.UNSUPPORTED,
    "NO_ACTION": JobStatus.UNSUPPORTED,
}


class JobStore:
    """In-memory, thread-safe record of real Core execution results."""

    def __init__(self, history_limit: int = 200) -> None:
        self.history_limit = max(10, history_limit)
        self._jobs: dict[str, Job] = {}
        self._order: list[str] = []
        self._lock = threading.RLock()

    def create(self, title: str, command: str | None = None, source: str = "core") -> Job:
        with self._lock:
            job = Job(id=str(uuid.uuid4()), title=title, command=command, source=source)
            job.steps.append(JobStep(id="core", title="Process command through A.R.I.S. Core"))
            self._append(job, JobEventType.CREATED, "Job created from a real Core request.")
            self._jobs[job.id] = job
            self._order.append(job.id)
            self._trim()
            return job

    def start(self, job_id: str) -> Job | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.status != JobStatus.QUEUED:
                return job
            job.status = JobStatus.RUNNING
            job.progress = 10
            job.current_step = "core"
            step = job.steps[0]
            step.status = JobStatus.RUNNING
            step.progress = 10
            step.started_at = utc_now()
            self._append(job, JobEventType.STARTED, "A.R.I.S. Core started processing the request.")
            self._append(job, JobEventType.STEP_STARTED, step.title, {"step_id": step.id})
            self._append(job, JobEventType.PROGRESS, "Job progress updated.", {"progress": job.progress})
            return job

    def complete_from_core(self, job_id: str, result: dict[str, Any]) -> Job | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.status == JobStatus.CANCELLED:
                return job
            raw_status = str(result.get("status", "FAILED")).upper()
            status = _CORE_TO_JOB_STATUS.get(raw_status, JobStatus.FAILED)
            previous_status = job.status
            pending_id = _pending_action_id(result)
            if status == JobStatus.NEEDS_CONFIRMATION and not pending_id:
                pending_id = None
            job.status = status
            job.result_status = raw_status
            job.result_message = str(result.get("message", raw_status))
            job.result = result
            job.pending_action_id = pending_id
            job.error = job.result_message if status == JobStatus.FAILED else None
            job.progress = 60 if status == JobStatus.NEEDS_CONFIRMATION else 100
            job.current_step = None if status in TERMINAL_JOB_STATUSES else "confirmation"
            self._complete_core_step(job, status, raw_status)
            if previous_status == JobStatus.NEEDS_CONFIRMATION and status != JobStatus.NEEDS_CONFIRMATION:
                self._resolve_confirmation_steps(job, status, raw_status)
            self._append_real_action_steps(job, result)
            if status == JobStatus.NEEDS_CONFIRMATION:
                self._append(
                    job,
                    JobEventType.NEEDS_CONFIRMATION,
                    job.result_message,
                    {"pending_action_id": pending_id, "approval_available": bool(pending_id)},
                )
            elif status == JobStatus.CANCELLED:
                self._finish(job, JobEventType.CANCELLED, job.result_message)
            elif status == JobStatus.FAILED:
                self._finish(job, JobEventType.FAILED, job.result_message)
            else:
                self._finish(job, JobEventType.COMPLETED, job.result_message, {"terminal_status": status.value})
            self._append(job, JobEventType.PROGRESS, "Job progress updated.", {"progress": job.progress})
            return job

    def complete_confirmation(self, pending_action_id: str | None, result: dict[str, Any]) -> Job | None:
        if not pending_action_id:
            return None
        with self._lock:
            job = self.find_by_pending_action(pending_action_id)
            if job is None:
                return None
            job.pending_action_id = None
            return self.complete_from_core(job.id, result)

    def fail(self, job_id: str, error: str) -> Job | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            job.status = JobStatus.FAILED
            job.progress = 100
            job.error = error
            job.result_status = JobStatus.FAILED.value
            job.result_message = error
            self._complete_core_step(job, JobStatus.FAILED, JobStatus.FAILED.value)
            self._finish(job, JobEventType.FAILED, error)
            return job

    def cancel(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return {"status": "NOT_FOUND", "message": f"Unknown job: {job_id}", "job": None}
            if not job.cancellable:
                return {
                    "status": "NOT_CANCELLABLE",
                    "message": f"Job in {job.status.value} state cannot be cancelled by the job endpoint.",
                    "job": job.to_dict(),
                }
            job.cancellation_requested = True
            job.status = JobStatus.CANCELLED
            job.progress = 100
            job.current_step = None
            job.result_status = JobStatus.CANCELLED.value
            job.result_message = "Job tracking cancelled. No process was killed and no tool was called."
            self._complete_core_step(job, JobStatus.CANCELLED, JobStatus.CANCELLED.value)
            self._finish(
                job,
                JobEventType.CANCELLED,
                job.result_message,
                {"execution_interrupted": False, "process_killed": False},
            )
            return {"status": "CANCELLED", "message": job.result_message, "job": job.to_dict()}

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def list(self, limit: int = 50) -> list[Job]:
        with self._lock:
            ids = self._order[-max(1, min(limit, 200)) :]
            return [self._jobs[job_id] for job_id in reversed(ids) if job_id in self._jobs]

    def active(self) -> list[Job]:
        with self._lock:
            return [job for job in self.list(self.history_limit) if job.status in {JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.NEEDS_CONFIRMATION}]

    def find_by_pending_action(self, pending_action_id: str) -> Job | None:
        with self._lock:
            return next((job for job in self._jobs.values() if job.pending_action_id == pending_action_id), None)

    def _complete_core_step(self, job: Job, status: JobStatus, result_status: str) -> None:
        step = job.steps[0]
        step.status = status
        step.progress = 60 if status == JobStatus.NEEDS_CONFIRMATION else 100
        step.completed_at = None if status == JobStatus.NEEDS_CONFIRMATION else utc_now()
        step.result_status = result_status
        if status != JobStatus.NEEDS_CONFIRMATION:
            self._append(job, JobEventType.STEP_COMPLETED, step.title, {"step_id": step.id, "result_status": result_status})

    def _append_real_action_steps(self, job: Job, result: dict[str, Any]) -> None:
        parsed = result.get("details", {}).get("parsed") if isinstance(result.get("details"), dict) else result.get("parsed")
        items = result.get("details", {}).get("items") if isinstance(result.get("details"), dict) else result.get("items")
        actions = parsed.get("actions", []) if isinstance(parsed, dict) else []
        result_items = items if isinstance(items, list) else []
        for index, action in enumerate(actions):
            if not isinstance(action, dict):
                continue
            tool_name = str(action.get("tool_name") or action.get("intent") or f"action-{index + 1}")
            item = result_items[index] if index < len(result_items) and isinstance(result_items[index], dict) else {}
            item_result = item.get("result") if isinstance(item.get("result"), dict) else {}
            raw_status = str(item.get("status") or item_result.get("status") or job.result_status or "PARTIAL").upper()
            status = _CORE_TO_JOB_STATUS.get(raw_status, JobStatus.PARTIAL)
            if any(step.id == f"action-{index + 1}" for step in job.steps):
                continue
            job.steps.append(
                JobStep(
                    id=f"action-{index + 1}",
                    title=tool_name,
                    status=status,
                    progress=100 if status != JobStatus.NEEDS_CONFIRMATION else 60,
                    started_at=job.created_at,
                    completed_at=None if status == JobStatus.NEEDS_CONFIRMATION else utc_now(),
                    result_status=raw_status,
                )
            )

    def _resolve_confirmation_steps(self, job: Job, status: JobStatus, result_status: str) -> None:
        for step in job.steps[1:]:
            if step.status != JobStatus.NEEDS_CONFIRMATION:
                continue
            step.status = status
            step.progress = 100
            step.completed_at = utc_now()
            step.result_status = result_status
            self._append(
                job,
                JobEventType.STEP_COMPLETED,
                step.title,
                {"step_id": step.id, "result_status": result_status},
            )

    def _finish(self, job: Job, event_type: JobEventType, message: str, data: dict[str, Any] | None = None) -> None:
        job.completed_at = utc_now()
        job.current_step = None
        self._append(job, event_type, message, data)

    def _append(self, job: Job, event_type: JobEventType, message: str, data: dict[str, Any] | None = None) -> None:
        job.updated_at = utc_now()
        job.events.append(JobEvent(event_type=event_type, message=message, data=data or {}))

    def _trim(self) -> None:
        while len(self._order) > self.history_limit:
            job_id = self._order.pop(0)
            self._jobs.pop(job_id, None)


def _pending_action_id(result: dict[str, Any]) -> str | None:
    details = result.get("details")
    pending = details.get("pending_confirmation") if isinstance(details, dict) else result.get("pending_confirmation")
    if isinstance(pending, dict) and pending.get("id"):
        return str(pending["id"])
    return None
