from __future__ import annotations

from pathlib import Path

from jarvis.backend import server
from jarvis.backend.orchestrator import create_runtime
from jarvis.core.job_store import JobStore
from jarvis.core.jobs import JobEventType, JobStatus


def test_job_store_creation_events_and_completion() -> None:
    store = JobStore()
    job = store.create("Greeting", command="witam", source="test")
    store.start(job.id)
    completed = store.complete_from_core(job.id, {"status": "OK", "message": "Ready"})

    assert completed is not None
    assert completed.status == JobStatus.COMPLETED
    assert completed.progress == 100
    assert [event.event_type for event in completed.events] == [
        JobEventType.CREATED,
        JobEventType.STARTED,
        JobEventType.STEP_STARTED,
        JobEventType.PROGRESS,
        JobEventType.STEP_COMPLETED,
        JobEventType.COMPLETED,
        JobEventType.PROGRESS,
    ]


def test_job_store_failed_and_history_listing() -> None:
    store = JobStore()
    first = store.create("First")
    second = store.create("Second")
    store.start(second.id)
    failed = store.fail(second.id, "real failure")

    assert failed is not None
    assert failed.status == JobStatus.FAILED
    assert failed.error == "real failure"
    assert [job.id for job in store.list()] == [second.id, first.id]


def test_job_cancel_is_cooperative_and_does_not_kill_processes() -> None:
    store = JobStore()
    job = store.create("Cancellable")
    store.start(job.id)
    result = store.cancel(job.id)

    assert result["status"] == "CANCELLED"
    assert result["job"]["cancellation_requested"] is True
    assert result["job"]["events"][-1]["data"] == {"execution_interrupted": False, "process_killed": False}


def test_runtime_tracks_confirmation_and_rejection(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("CONTROL")
    result = runtime.handle_user_input("zrob backup projektu jarvisa", source="test")
    job = runtime.jobs.get(result["job_id"])

    assert result["status"] == "NEEDS_CONFIRMATION"
    assert job is not None
    assert job.status == JobStatus.NEEDS_CONFIRMATION
    assert job.pending_action_id

    rejected = runtime.confirm_pending_action(False, pending_id=job.pending_action_id)
    updated = runtime.jobs.get(job.id)
    assert rejected["job_id"] == job.id
    assert updated is not None
    assert updated.status == JobStatus.CANCELLED
    assert updated.pending_action_id is None
    assert updated.steps[-1].status == JobStatus.CANCELLED
    assert updated.steps[-1].result_status == "CANCELLED"


def test_job_endpoints_read_and_cancel_without_direct_execution(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    server._runtime = runtime
    try:
        core_result = server.core_input(server.CoreInputRequest(message="witam"))
        job_id = core_result["job_id"]
        listed = server.jobs()
        detail = server.job_detail(job_id)
        events = server.job_events(job_id)
        running = runtime.jobs.create("Manual running job")
        runtime.jobs.start(running.id)
        cancelled = server.cancel_job(running.id)

        assert listed["jobs"][0]["id"] == job_id
        assert detail["job"]["status"] == "COMPLETED"
        assert events["events"][0]["type"] == "job.created"
        assert cancelled["status"] == "CANCELLED"
        assert cancelled["job"]["events"][-1]["data"]["process_killed"] is False
    finally:
        server._runtime = None
