from pathlib import Path

from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus


def test_connector_registry_loads_phase1_connectors(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    assert runtime.connectors.get("windows") is not None
    assert runtime.connectors.get("browser") is not None
    assert runtime.connectors.get("android_ntfy") is not None


def test_android_ntfy_health_is_not_configured_without_topic(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    connector = runtime.connectors.get("android_ntfy")
    assert connector is not None
    health = connector.health_check()
    assert health.status == FeatureStatus.NOT_CONFIGURED
