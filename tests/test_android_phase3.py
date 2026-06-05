import json
from pathlib import Path

from jarvis.android.adb_bridge import parse_adb_devices
from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus


def _write_config(root: Path, config: dict[str, object]) -> None:
    data_dir = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "config.json").write_text(json.dumps(config), encoding="utf-8")


def test_phase3_android_connectors_and_tools_are_registered(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    for connector_id in [
        "android_localsend",
        "android_syncthing",
        "android_kde_connect",
        "android_adb",
        "android_scrcpy",
    ]:
        assert runtime.connectors.get(connector_id) is not None
    for tool_name in [
        "android.status",
        "android.send_text",
        "android.syncthing_send_text",
        "android.send_file",
        "android.adb_status",
        "android.kdeconnect_ping",
        "android.kdeconnect_share",
        "android.scrcpy_launch",
        "android.localsend_launch",
    ]:
        assert runtime.tools.get(tool_name) is not None


def test_android_status_report_includes_phase3_bridges(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    report = runtime.android_status()
    names = {check["name"] for check in report["checks"]}
    assert {
        "android_ntfy",
        "android_localsend",
        "android_syncthing",
        "android_kde_connect",
        "android_adb",
        "android_scrcpy",
    }.issubset(names)
    assert "Android bridges working" in report["summary"]


def test_syncthing_text_delivery_writes_real_file(tmp_path: Path) -> None:
    shared = tmp_path / "phone_sync"
    shared.mkdir()
    _write_config(tmp_path, {"android": {"syncthing": {"shared_folder": str(shared)}}})
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")

    result = runtime.broker.execute(
        "android.send_text",
        args={"title": "Test", "message": "Hello Android"},
    )

    assert result.status == ActionStatus.SUCCESS
    assert result.data["provider"] == "syncthing"
    assert result.data["delivery_status"] == "QUEUED"
    delivered = Path(str(result.data["path"]))
    assert delivered.exists()
    assert result.verification["path_exists"] is True
    assert "Hello Android" in delivered.read_text(encoding="utf-8")


def test_android_send_text_not_configured_reports_delivery_status(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")

    result = runtime.broker.execute(
        "android.send_text",
        args={"title": "Test", "message": "Hello Android"},
    )

    assert result.status == ActionStatus.NOT_CONFIGURED
    assert result.data["delivery_status"] == "NOT_CONFIGURED"


def test_android_send_text_logs_delivery_attempt(tmp_path: Path) -> None:
    shared = tmp_path / "phone_sync"
    shared.mkdir()
    _write_config(tmp_path, {"android": {"syncthing": {"shared_folder": str(shared)}}})
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")

    result = runtime.broker.execute(
        "android.send_text",
        args={"title": "Test", "message": "Hello Android"},
    )

    assert result.status == ActionStatus.SUCCESS
    log_text = (tmp_path / "logs" / "actions.jsonl").read_text(encoding="utf-8")
    assert "android.send_text" in log_text
    assert "QUEUED" in log_text


def test_send_file_requires_control_and_confirmation_then_uses_syncthing(tmp_path: Path) -> None:
    shared = tmp_path / "phone_sync"
    shared.mkdir()
    source = tmp_path / "hello.txt"
    source.write_text("hello", encoding="utf-8")
    _write_config(tmp_path, {"android": {"syncthing": {"shared_folder": str(shared)}}})
    runtime = create_runtime(tmp_path)

    blocked = runtime.broker.execute("android.send_file", args={"source": str(source)})
    assert blocked.status == ActionStatus.BLOCKED

    runtime.set_mode("CONTROL")
    needs_confirmation = runtime.broker.execute("android.send_file", args={"source": str(source)})
    assert needs_confirmation.status == ActionStatus.NEEDS_CONFIRMATION

    sent = runtime.broker.execute(
        "android.send_file",
        args={"source": str(source)},
        confirmed=True,
        confirmation_kind="voice",
    )
    assert sent.status == ActionStatus.SUCCESS
    assert sent.data["delivery_status"] == "QUEUED"
    assert Path(str(sent.data["path"])).exists()


def test_adb_devices_parser_handles_authorized_and_unauthorized() -> None:
    output = """List of devices attached
ABC123 device product:test model:Phone device:test
XYZ789 unauthorized usb:1-1
"""
    devices = parse_adb_devices(output)
    assert devices[0].serial == "ABC123"
    assert devices[0].state == "device"
    assert "model:Phone" in devices[0].details
    assert devices[1].state == "unauthorized"


def test_explicit_missing_android_executables_report_not_configured(tmp_path: Path) -> None:
    missing = str(tmp_path / "missing.exe")
    _write_config(
        tmp_path,
        {
            "android": {
                "localsend": {"app_path": missing, "cli_path": missing},
                "kde_connect": {"cli_path": missing},
                "adb": {"adb_path": missing},
                "scrcpy": {"scrcpy_path": missing},
            }
        },
    )
    runtime = create_runtime(tmp_path)
    statuses = {check["name"]: check["status"] for check in runtime.android_status()["checks"]}
    assert statuses["android_localsend"] == FeatureStatus.NOT_CONFIGURED.value
    assert statuses["android_kde_connect"] == FeatureStatus.NOT_CONFIGURED.value
    assert statuses["android_adb"] == FeatureStatus.NOT_CONFIGURED.value
    assert statuses["android_scrcpy"] == FeatureStatus.NOT_CONFIGURED.value
