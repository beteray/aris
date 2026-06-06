from pathlib import Path

from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus, HealthCheck


def test_health_report_marks_unconfigured_features_honestly(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    report = runtime.health_monitor.run_checks()
    checks = {check.name: check for check in report.checks}
    assert checks["permissions"].status == FeatureStatus.WORKING
    assert checks["action_broker"].status == FeatureStatus.WORKING
    assert checks["voice_input"].status == FeatureStatus.NOT_CONFIGURED
    assert checks["voice_output"].status == FeatureStatus.NOT_CONFIGURED
    assert checks["web_search"].status == FeatureStatus.NOT_CONFIGURED
    assert checks["ncu"].status == FeatureStatus.WORKING
    assert checks["app_connector_builder"].status == FeatureStatus.WORKING
    assert checks["context_stack"].status == FeatureStatus.WORKING
    assert checks["action_queue"].status == FeatureStatus.WORKING
    assert checks["simulation_engine"].status == FeatureStatus.WORKING
    assert checks["undo_manager"].status == FeatureStatus.WORKING
    assert checks["last_errors"].status == FeatureStatus.WORKING
    assert "functions working" in report.to_dict()["summary"]


def test_feature_status_serialization_uses_shared_values() -> None:
    expected = {"WORKING", "PARTIAL", "NOT_CONFIGURED", "COMING_SOON", "DISABLED", "ERROR", "UNSUPPORTED"}
    assert {status.value for status in FeatureStatus} == expected
    check = HealthCheck(name="x", status=FeatureStatus.PARTIAL, message="partial", details={"a": 1})
    assert check.to_dict() == {"name": "x", "status": "PARTIAL", "message": "partial", "details": {"a": 1}}
