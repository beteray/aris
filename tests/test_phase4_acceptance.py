from pathlib import Path

from tools.check_phase4 import PHASE4_CONNECTORS, PHASE4_TOOLS, run_phase4_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_phase4_acceptance_core_checks_pass_without_previous_regression() -> None:
    results = run_phase4_checks(PROJECT_ROOT, include_previous=False)
    failures = [item.to_dict() for item in results if not item.passed]
    assert failures == []


def test_phase4_acceptance_tracks_required_tools_and_connectors() -> None:
    assert {
        "windows",
        "browser",
        "android",
        "file_explorer",
        "media",
        "spotify",
        "discord",
        "obs",
        "vscode",
        "game_launcher",
        "windows_settings",
    } == PHASE4_CONNECTORS
    assert {
        "app_connector.list",
        "app_connector.status",
        "app_connector.launch",
        "app_connector.search",
        "app_connector.capabilities",
        "vscode.open_path",
        "connector_builder.create",
        "connector_builder.list",
        "connector_builder.inspect_process",
        "connector_builder.teach_macro",
    } == PHASE4_TOOLS
