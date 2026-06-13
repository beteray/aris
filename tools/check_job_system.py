from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient

from jarvis.backend import server
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.server import app
from jarvis.core.jobs import JobEventType, JobStatus
from tools.check_premium_frontend import run_premium_frontend_checks


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


def _git_lines(root: Path, *args: str) -> list[str]:
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return [line.strip() for line in result.stdout.splitlines() if line.strip()] if result.returncode == 0 else []


def run_job_system_checks(root: Path) -> list[Check]:
    jobs_source = _read(root / "jarvis" / "core" / "jobs.py")
    store_source = _read(root / "jarvis" / "core" / "job_store.py")
    server_source = _read(root / "jarvis" / "backend" / "server.py")
    orchestrator_source = _read(root / "jarvis" / "backend" / "orchestrator.py")
    frontend = root / "frontend" / "aris-desktop" / "src"
    frontend_sources = {
        path.relative_to(frontend).as_posix(): _read(path)
        for path in frontend.rglob("*")
        if path.is_file() and path.suffix in {".ts", ".tsx"}
    }
    all_frontend = "\n".join(frontend_sources.values())
    api = frontend_sources.get("lib/arisApi.ts", "")
    feed = frontend_sources.get("components/JobFeed.tsx", "")
    shell = frontend_sources.get("layout/AppShell.tsx", "")
    raw_fetch_files = sorted(path for path, text in frontend_sources.items() if "fetch(" in text)
    expected_statuses = {
        "QUEUED", "RUNNING", "NEEDS_CONFIRMATION", "COMPLETED", "FAILED",
        "CANCELLED", "PARTIAL", "NOT_CONFIGURED", "UNSUPPORTED",
    }
    expected_events = {
        "job.created", "job.started", "job.step.started", "job.step.completed",
        "job.progress", "job.needs_confirmation", "job.completed", "job.failed", "job.cancelled",
    }

    with tempfile.TemporaryDirectory(prefix="aris_job_check_") as tmp:
        runtime = create_runtime(Path(tmp))
        greeting = runtime.handle_user_input("witam", source="checker")
        greeting_job = runtime.jobs.get(str(greeting.get("job_id")))
        runtime.set_mode("CONTROL")
        risky = runtime.handle_user_input("zrob backup projektu jarvisa", source="checker")
        risky_job = runtime.jobs.get(str(risky.get("job_id")))
        pending_id = risky_job.pending_action_id if risky_job else None
        rejected = runtime.confirm_pending_action(False, pending_id=pending_id)
        rejected_job = runtime.jobs.get(str(risky.get("job_id")))
        running = runtime.jobs.create("Checker cancellation")
        runtime.jobs.start(running.id)
        cancelled = runtime.jobs.cancel(running.id)

        previous_runtime = server._runtime
        server._runtime = runtime
        try:
            client = TestClient(app, client=("127.0.0.1", 50000))
            listed = client.get("/jobs")
            detail = client.get(f"/jobs/{greeting['job_id']}")
            events = client.get(f"/jobs/{greeting['job_id']}/events")
            allowed = client.options(
                "/jobs",
                headers={"Origin": "http://127.0.0.1:1420", "Access-Control-Request-Method": "GET"},
            )
            denied = client.options(
                "/jobs",
                headers={"Origin": "https://example.com", "Access-Control-Request-Method": "GET"},
            )
        finally:
            server._runtime = previous_runtime

    tracked_artifacts = _git_lines(
        root,
        "ls-files",
        "--",
        "frontend/aris-desktop/node_modules",
        "frontend/aris-desktop/dist",
        "frontend/aris-desktop/.vite",
        "frontend/aris-desktop/src-tauri/target",
    )
    premium_failures = [check.name for check in run_premium_frontend_checks(root) if not check.passed]
    unsafe_cancel_markers = [marker for marker in ["subprocess", "os.kill", "terminate(", "Stop-Process"] if marker in store_source]

    return [
        Check("job_model_and_store_exist", bool(jobs_source and store_source), {}),
        Check("job_statuses_explicit", expected_statuses <= {status.value for status in JobStatus}, {"statuses": sorted(status.value for status in JobStatus)}),
        Check("job_event_types_explicit", expected_events <= {event.value for event in JobEventType}, {"events": sorted(event.value for event in JobEventType)}),
        Check(
            "core_input_creates_real_completed_job",
            bool(greeting_job and greeting_job.status == JobStatus.COMPLETED and greeting_job.result_status == "OK"),
            {"job": greeting_job.to_dict() if greeting_job else None},
        ),
        Check(
            "confirmation_and_rejection_update_job",
            bool(risky_job and pending_id and rejected.get("job_id") == risky_job.id and rejected_job and rejected_job.status == JobStatus.CANCELLED),
            {"pending_id": pending_id, "rejected": rejected},
        ),
        Check(
            "cancel_is_cooperative_only",
            cancelled.get("status") == "CANCELLED"
            and cancelled.get("job", {}).get("events", [])[-1].get("data", {}).get("process_killed") is False
            and not unsafe_cancel_markers,
            {"unsafe_markers": unsafe_cancel_markers, "result": cancelled},
        ),
        Check(
            "safe_job_endpoints",
            all(marker in server_source for marker in ['@app.get("/jobs")', '@app.get("/jobs/{job_id}")', '@app.get("/jobs/{job_id}/events")', '@app.post("/jobs/{job_id}/cancel")'])
            and listed.status_code == 200 and detail.status_code == 200 and events.status_code == 200,
            {},
        ),
        Check(
            "jobs_integrate_existing_core_only",
            "self.aris_core().handle_user_input" in orchestrator_source
            and "self.jobs.complete_from_core" in orchestrator_source
            and ".broker.execute(" not in store_source,
            {},
        ),
        Check(
            "frontend_live_feed_contract",
            all(marker in api for marker in ["/jobs?limit=", "/events", "/cancel", "getJobs", "getJob", "cancelJob"])
            and all(marker in feed for marker in ["LIVE TASK FEED", "Structured events", "Backend disconnected - no live task data.", "selected.cancellable"])
            and all(marker in shell for marker in ["setInterval", "setJobs([])", "refreshJobs"])
            and shell.count("setConnection(result.connection)") >= 4,
            {},
        ),
        Check("frontend_fetch_is_centralized", raw_fetch_files == ["lib/arisApi.ts"] and "confirmed: true" not in all_frontend, {"raw_fetch_files": raw_fetch_files}),
        Check(
            "localhost_cors_preserved",
            'allow_origins=["*"]' not in server_source
            and allowed.headers.get("access-control-allow-origin") == "http://127.0.0.1:1420"
            and denied.headers.get("access-control-allow-origin") is None,
            {},
        ),
        Check("premium_frontend_regression", not premium_failures, {"failures": premium_failures}),
        Check("build_artifacts_not_tracked", not tracked_artifacts, {"tracked": tracked_artifacts}),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check A.R.I.S. TASK-1 real Job System and live task feed.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_job_system_checks(Path(args.root).resolve())
    failures = [check for check in checks if not check.passed]
    payload = {
        "overall_status": "PASS" if not failures else "FAIL",
        "passed": len(checks) - len(failures),
        "total": len(checks),
        "checks": [check.to_dict() for check in checks],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"A.R.I.S. Job System TASK-1: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
