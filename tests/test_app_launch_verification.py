from __future__ import annotations

import sys
from pathlib import Path

from jarvis.backend.config import load_config
from jarvis.connectors.app_connector_base import AppConnectorDefinition, ApplicationConnector


def test_application_connector_reports_real_launch_verification(tmp_path: Path) -> None:
    connector = ApplicationConnector(
        AppConnectorDefinition(
            connector_id="verification_test",
            display_name="Verification Test",
            executable=sys.executable,
            process_names=[Path(sys.executable).name],
        ),
        load_config(tmp_path),
    )

    result = connector.launch(["-c", "import time; time.sleep(0.5)"])

    assert result["verified"] is True
    assert result["verification_method"] in {"configured_process_detected", "launched_executable_running"}
    assert result["verification_note"]
