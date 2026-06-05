import json
import sys
from pathlib import Path

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus


def _write_config(root: Path, config: dict[str, object]) -> None:
    data_dir = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "config.json").write_text(json.dumps(config), encoding="utf-8")


def test_phase4_app_connectors_and_tools_are_registered(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    for connector_id in ["spotify", "discord", "obs", "vscode", "game_launcher"]:
        assert runtime.connectors.get(connector_id) is not None
    for tool_name in [
        "app_connector.list",
        "app_connector.status",
        "app_connector.launch",
        "vscode.open_path",
        "connector_builder.create",
        "connector_builder.list",
        "connector_builder.inspect_process",
        "connector_builder.teach_macro",
    ]:
        assert runtime.tools.get(tool_name) is not None


def test_configured_app_connector_reports_launchable(tmp_path: Path) -> None:
    _write_config(
        tmp_path,
        {
            "application_connectors": {
                "discord": {
                    "executable": sys.executable,
                    "process_names": [Path(sys.executable).name],
                    "fallback_commands": [],
                }
            }
        },
    )
    runtime = create_runtime(tmp_path)
    result = runtime.broker.execute("app_connector.status", args={"connector_id": "discord"})
    assert result.status == ActionStatus.SUCCESS
    assert result.data["health"]["status"] in {FeatureStatus.WORKING.value, FeatureStatus.PARTIAL.value}


def test_app_connector_launch_requires_assist_mode(tmp_path: Path) -> None:
    _write_config(
        tmp_path,
        {
            "application_connectors": {
                "discord": {
                    "executable": sys.executable,
                    "process_names": [Path(sys.executable).name],
                    "fallback_commands": [],
                }
            }
        },
    )
    runtime = create_runtime(tmp_path)
    blocked = runtime.broker.execute(
        "app_connector.launch",
        args={"connector_id": "discord", "extra_args": ["-c", "import time; time.sleep(1)"]},
    )
    assert blocked.status == ActionStatus.BLOCKED
    runtime.set_mode("ASSIST")
    launched = runtime.broker.execute(
        "app_connector.launch",
        args={"connector_id": "discord", "extra_args": ["-c", "import time; time.sleep(1)"]},
    )
    assert launched.status == ActionStatus.SUCCESS
    assert launched.data["connector_id"] == "discord"


def test_connector_builder_creates_registers_and_persists_custom_connector(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    result = runtime.broker.execute(
        "connector_builder.create",
        args={
            "name": "Test App",
            "executable": sys.executable,
            "process_name": Path(sys.executable).name,
        },
    )
    assert result.status == ActionStatus.SUCCESS
    connector_id = result.data["manifest"]["connector_id"]
    assert connector_id == "custom_test_app"
    assert runtime.connectors.get(connector_id) is not None

    reloaded = create_runtime(tmp_path)
    assert reloaded.connectors.get(connector_id) is not None
    listed = reloaded.broker.execute("connector_builder.list")
    assert listed.data["manifests"][0]["connector_id"] == connector_id


def test_connector_builder_teaches_real_macro(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    runtime.broker.execute(
        "connector_builder.create",
        args={"name": "Macro App", "executable": sys.executable, "process_name": Path(sys.executable).name},
    )
    taught = runtime.broker.execute(
        "connector_builder.teach_macro",
        args={
            "connector_id": "custom_macro_app",
            "phrase": "odpal macro app",
            "expansion": "odpal Discord",
        },
    )
    assert taught.status == ActionStatus.SUCCESS
    parsed = runtime.ncu.parse("odpal macro app")
    assert parsed.macro_expanded_from == "odpal macro app"
    assert parsed.actions[0].tool_name == "app_connector.launch"


def test_ncu_routes_app_connector_status(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    parsed = runtime.ncu.parse("sprawdź status Discord")
    assert parsed.actions[0].tool_name == "app_connector.status"
    assert parsed.actions[0].args == {"connector_id": "discord"}
