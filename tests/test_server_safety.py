from pathlib import Path

from jarvis.backend import server
from jarvis.backend.orchestrator import create_runtime


def test_scrcpy_api_does_not_fake_confirmation(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("CONTROL")
    server._runtime = runtime
    try:
        unconfirmed = server.android_launch_scrcpy(server.ConfirmRequest())
        assert unconfirmed["status"] == "NEEDS_CONFIRMATION"

        confirmed = server.android_launch_scrcpy(
            server.ConfirmRequest(confirmed=True, confirmation_kind="voice")
        )
        assert confirmed["status"] in {"NOT_CONFIGURED", "ERROR", "SUCCESS"}
    finally:
        server._runtime = None


def test_advanced_status_endpoints_use_broker(tmp_path: Path) -> None:
    server._runtime = create_runtime(tmp_path)
    try:
        assert server.setup_status()["status"] == "SUCCESS"
        assert server.brain_dashboard()["status"] == "SUCCESS"
        assert server.autopilot_status()["status"] == "SUCCESS"
    finally:
        server._runtime = None
