from __future__ import annotations

import json
import socket
from pathlib import Path

import pytest

from jarvis.ai.natural_command_understanding import NcuAction, ParsedCommand
from jarvis.backend import server
from jarvis.backend.action_types import ActionStatus, ToolExecution
from jarvis.backend.api_security import evaluate_bind_safety
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.permissions import PermissionMode, RiskLevel
from jarvis.backend.status import FeatureStatus
from jarvis.backend.tool_registry import ToolSpec
from jarvis.internet.page_reader import _SafeRedirectHandler, validate_public_url


def _pending_medium_action(tmp_path: Path) -> tuple[object, dict[str, object], list[str]]:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("CONTROL")
    executions: list[str] = []
    runtime.tools.register(
        ToolSpec(
            name="test.pending",
            description="Phase 0 pending confirmation test.",
            risk=RiskLevel.MEDIUM_RISK,
            required_mode=PermissionMode.CONTROL,
            handler=lambda _args, _context: executions.append("ran") or ToolExecution.success("ran"),
        )
    )
    parsed = ParsedCommand(
        original_text="test pending",
        language="en",
        confidence=1.0,
        goal="test",
        actions=[
            NcuAction(
                intent="test",
                target=None,
                risk=RiskLevel.MEDIUM_RISK.value,
                requires_confirmation=True,
                required_confirmation="voice",
                tool_name="test.pending",
            )
        ],
    )
    initial = runtime.action_queue.run_parsed_command(parsed)
    return runtime, initial, executions


def test_confirmation_true_approves_matching_pending_action(tmp_path: Path) -> None:
    runtime, initial, executions = _pending_medium_action(tmp_path)
    pending_id = str(initial["pending_confirmation"]["id"])  # type: ignore[index]
    result = runtime.confirm_pending_action(True, "voice", pending_id)
    assert result["status"] == "COMPLETED"
    assert executions == ["ran"]


@pytest.mark.parametrize("confirmed", [False, None])
def test_confirmation_false_or_missing_never_executes(tmp_path: Path, confirmed: bool | None) -> None:
    runtime, initial, executions = _pending_medium_action(tmp_path)
    pending_id = str(initial["pending_confirmation"]["id"])  # type: ignore[index]
    result = runtime.confirm_pending_action(confirmed, "voice", pending_id)
    assert result["status"] == "CANCELLED"
    assert executions == []


def test_invalid_pending_id_never_executes(tmp_path: Path) -> None:
    runtime, _initial, executions = _pending_medium_action(tmp_path)
    result = runtime.confirm_pending_action(True, "voice", "wrong-id")
    assert result["status"] == "INVALID_PENDING_CONFIRMATION"
    assert executions == []
    assert runtime.action_queue.pending_confirmation() is not None


def test_missing_pending_id_never_approves(tmp_path: Path) -> None:
    runtime, _initial, executions = _pending_medium_action(tmp_path)
    result = runtime.confirm_pending_action(True, "voice")
    assert result["status"] == "INVALID_PENDING_CONFIRMATION"
    assert executions == []


def test_server_confirmation_endpoint_respects_false(tmp_path: Path) -> None:
    runtime, initial, executions = _pending_medium_action(tmp_path)
    server._runtime = runtime
    try:
        pending_id = str(initial["pending_confirmation"]["id"])  # type: ignore[index]
        result = server.confirm_command(server.ConfirmRequest(confirmed=False, pending_action_id=pending_id))
        assert result["status"] == "CANCELLED"
        assert executions == []
    finally:
        server._runtime = None


def test_server_confirmation_endpoint_approves_only_matching_id(tmp_path: Path) -> None:
    runtime, initial, executions = _pending_medium_action(tmp_path)
    server._runtime = runtime
    try:
        missing_id = server.confirm_command(server.ConfirmRequest(confirmed=True, confirmation_kind="voice"))
        assert missing_id["status"] == "INVALID_PENDING_CONFIRMATION"
        pending_id = str(initial["pending_confirmation"]["id"])  # type: ignore[index]
        approved = server.confirm_command(
            server.ConfirmRequest(confirmed=True, confirmation_kind="voice", pending_action_id=pending_id)
        )
        assert approved["status"] == "COMPLETED"
        assert executions == ["ran"]
    finally:
        server._runtime = None


def test_invalid_confirmation_value_is_rejected_by_request_model() -> None:
    with pytest.raises(Exception):
        server.ConfirmRequest(confirmed="yes")  # type: ignore[arg-type]


def test_backend_public_bind_requires_token() -> None:
    assert evaluate_bind_safety("127.0.0.1", token="").allowed is True
    unsafe = evaluate_bind_safety("0.0.0.0", token="")
    assert unsafe.allowed is False
    assert unsafe.status == "UNSAFE_CONFIG"
    assert evaluate_bind_safety("0.0.0.0", token="secret").allowed is True


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost",
        "http://127.0.0.1",
        "http://192.168.1.5",
        "http://10.2.3.4",
        "http://172.16.0.2",
        "http://169.254.169.254/latest/meta-data",
        "file:///etc/passwd",
    ],
)
def test_page_reader_blocks_unsafe_addresses(url: str) -> None:
    with pytest.raises(ValueError, match="unsafe/private|public http"):
        validate_public_url(url)


def test_page_reader_allows_resolved_public_address(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    )
    assert validate_public_url("https://example.com/page") == "https://example.com/page"


def test_page_reader_blocks_redirect_to_private_address() -> None:
    with pytest.raises(ValueError, match="unsafe/private"):
        _SafeRedirectHandler().redirect_request(
            None,  # type: ignore[arg-type]
            None,
            302,
            "Found",
            {},
            "http://127.0.0.1/private",
        )


def test_web_search_never_opens_browser_silently(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runtime = create_runtime(tmp_path)
    opened: list[str] = []
    monkeypatch.setattr("jarvis.tools.web_tools.webbrowser.open", lambda url, new=0: opened.append(url) or True)
    result = runtime.broker.execute("web.search", args={"query": "current news"})
    assert result.status == ActionStatus.NOT_CONFIGURED
    assert result.data["browser_opened"] is False
    assert result.data["suggested_tool"] == "browser.open_search"
    assert opened == []
    assert runtime.tools.get("browser.open_search").risk == RiskLevel.LOW_RISK  # type: ignore[union-attr]


def test_android_retry_does_not_duplicate_or_claim_delivery(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    sent = runtime.broker.execute("android.send_text", args={"message": "queued"})
    before = runtime.android_bridge.load_queue()
    retried = runtime.android_bridge.retry_queue(runtime.connectors)
    after = runtime.android_bridge.load_queue()
    assert sent.data["delivery_status"] == "NOT_CONFIGURED"
    assert len(before) == len(after) == 1
    assert after[0].status == "QUEUED"
    assert "DELIVERED" not in str(retried.data)


def test_plan_only_health_is_partial(tmp_path: Path) -> None:
    plugin_dir = tmp_path / "jarvis" / "plugins" / "manifest_only"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(
        json.dumps({"name": "manifest_only", "enabled": True, "tools": ["system.status"]}),
        encoding="utf-8",
    )
    runtime = create_runtime(tmp_path)
    assert runtime.mode_planner.health_check().status == FeatureStatus.PARTIAL
    assert runtime.routines.health_check().status == FeatureStatus.PARTIAL
    plugin_checks = runtime.plugins.health_checks(runtime.tools)
    assert plugin_checks
    assert all(check.status in {FeatureStatus.PARTIAL, FeatureStatus.DISABLED, FeatureStatus.ERROR} for check in plugin_checks)


def test_machine_generated_registry_is_ignored_and_missing_file_is_supported(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    assert (tmp_path / "data" / "app_registry.json").exists()
    assert runtime.app_discovery.registry.entries == {}
