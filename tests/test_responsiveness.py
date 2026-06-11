from pathlib import Path

from jarvis.backend.orchestrator import create_runtime
from tools.check_responsiveness import run_responsiveness_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_responsiveness_checker_passes() -> None:
    failures = [item.to_dict() for item in run_responsiveness_checks(PROJECT_ROOT) if not item.passed]
    assert failures == []


def test_runtime_activity_cancel_ignores_late_result(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    request_id = runtime.runtime_activity.begin("slow request", "test")
    cancelled = runtime.runtime_activity.cancel(request_id)
    visible = runtime.runtime_activity.finish(request_id, {"status": "OK", "message": "late"})
    status = runtime.runtime_activity.status()

    assert cancelled["status"] == "CANCELLED"
    assert visible is False
    assert status["active_request"] is None
    assert status["last_request"]["late_result_ignored"] is True


def test_model_runtime_status_does_not_probe_ollama(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.ollama.is_running = lambda: (_ for _ in ()).throw(AssertionError("network probe"))  # type: ignore[method-assign]

    status = runtime.model_runtime.status()

    assert status["background"] is True
    assert status["blocks_gui"] is False
