import json
from pathlib import Path

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.action_types import ToolExecution
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.permissions import PermissionMode, RiskLevel
from jarvis.backend.tool_registry import ToolSpec


def test_system_status_runs_in_safe_mode(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    result = runtime.broker.execute("system.status")
    assert result.status == ActionStatus.SUCCESS
    assert "cpu_percent" in result.data


def test_low_risk_tool_blocked_in_safe_mode(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    result = runtime.broker.execute("app.launch", args={"app": "notepad"})
    assert result.status == ActionStatus.BLOCKED
    assert "ASSIST" in result.message


def test_note_create_persists_and_logs_in_assist_mode(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    result = runtime.broker.execute(
        "notes.create",
        args={"title": "Test", "content": "A real note"},
    )
    assert result.status == ActionStatus.SUCCESS
    notes = runtime.memory.list_notes()
    assert notes[0].title == "Test"
    assert (tmp_path / "logs" / "actions.jsonl").exists()
    assert (tmp_path / "logs" / "memory.jsonl").exists()


def test_emergency_stop_blocks_non_read_only_actions(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    runtime.broker.trigger_emergency_stop(source="test")
    blocked = runtime.broker.execute(
        "notes.create",
        args={"title": "Blocked", "content": "Should not save"},
    )
    read_only = runtime.broker.execute("system.status")
    assert blocked.status == ActionStatus.BLOCKED
    assert read_only.status == ActionStatus.SUCCESS
    assert runtime.broker.state.mode.value == "SAFE"


def test_ntfy_reports_not_configured_without_topic(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    result = runtime.broker.execute(
        "android.ntfy_send",
        args={"title": "Jarvis", "message": "test"},
    )
    assert result.status == ActionStatus.NOT_CONFIGURED


def test_broker_logs_rich_action_result_fields(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    result = runtime.broker.execute(
        "system.status",
        args={
            "__parsed_intent": "system_status",
            "__action_plan": {"intent": "system_status", "tool_name": "system.status"},
        },
        original_command="  STATUS  ",
    )
    assert result.status == ActionStatus.SUCCESS

    entries = [
        json.loads(line)
        for line in (tmp_path / "logs" / "actions.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    entry = next(item for item in reversed(entries) if item.get("event") == "action_result")
    assert entry["original_command"] == "  STATUS  "
    assert entry["normalized_command"] == "status"
    assert entry["parsed_intent"] == "system_status"
    assert entry["action_plan"]["tool_name"] == "system.status"
    assert entry["tool_or_connector"] == "system.status"
    assert entry["args_summary"] == {}
    assert entry["risk_level"] == "READ_ONLY"
    assert entry["confirmation_required"] is False
    assert entry["confirmation_result"]["confirmed"] is False
    assert entry["execution_result"] == "SUCCESS"
    assert isinstance(entry["verification_result"], dict)
    assert entry["error_message"] is None
    assert entry["reversible"] is False


def test_queue_logs_parsed_intent_and_action_plan(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    runtime.context_stack.set("last_assistant_answer", "Safe note", source="test")

    result = runtime.handle_natural_command("zapisz to")
    assert result["status"] == "SUCCESS"

    entries = [
        json.loads(line)
        for line in (tmp_path / "logs" / "actions.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    entry = next(
        item
        for item in reversed(entries)
        if item.get("event") == "action_result" and item.get("tool_name") == "notes.create"
    )
    assert entry["parsed_intent"] == "create_note"
    assert entry["action_plan"]["intent"] == "create_note"
    assert entry["args_summary"]["content"] == "Safe note"


def test_missing_tool_returns_feedback(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    result = runtime.broker.execute("missing.tool")
    assert result.status == ActionStatus.NOT_FOUND
    assert result.data["feedback"]["module_name"] == "missing"


def test_disabled_tool_returns_not_configured(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.tools.register(
        ToolSpec(
            name="test.disabled",
            description="Disabled test tool.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=lambda _args, _context: ToolExecution.success("should not run"),
            enabled=False,
        )
    )
    result = runtime.broker.execute("test.disabled")
    assert result.status == ActionStatus.NOT_CONFIGURED
    assert result.data["feedback"]["suggested_next_step"]


def test_typed_confirmation_missing_for_critical_tool(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ADMIN")
    runtime.tools.register(
        ToolSpec(
            name="test.critical",
            description="Critical test tool.",
            risk=RiskLevel.CRITICAL_RISK,
            required_mode=PermissionMode.ADMIN,
            handler=lambda _args, _context: ToolExecution.success("critical ran"),
        )
    )
    result = runtime.broker.execute("test.critical", confirmed=True, confirmation_kind="popup")
    assert result.status == ActionStatus.NEEDS_CONFIRMATION
    assert result.required_confirmation == "typed"


def test_not_configured_module_feedback(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    result = runtime.broker.execute("android.send_text", args={"message": "hello"})
    assert result.status == ActionStatus.NOT_CONFIGURED
    assert result.data["delivery_status"] == "NOT_CONFIGURED"
    assert "Android" in result.data["feedback"]["human_message"]


def test_verification_failure_is_logged(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.tools.register(
        ToolSpec(
            name="test.verify_false",
            description="Verification false test tool.",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=lambda _args, _context: ToolExecution.success(
                "ran but verification failed",
                verification={"verified": False, "reason": "test"},
            ),
        )
    )
    result = runtime.broker.execute("test.verify_false")
    assert result.status == ActionStatus.SUCCESS
    assert result.verification["verified"] is False
    log_text = (tmp_path / "logs" / "actions.jsonl").read_text(encoding="utf-8")
    assert '"verified": false' in log_text
