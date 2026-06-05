from jarvis.backend.context_stack import ContextStack


def test_context_stack_returns_latest_and_recent_entries() -> None:
    context = ContextStack(max_entries=3)
    context.set("last_user_command", "status", source="test")
    context.set("last_assistant_answer", "OK", source="test")
    assert context.get("last_user_command") == "status"
    assert context.resolve_reference("to") == "OK"
    snapshot = context.snapshot()
    assert "last_assistant_answer" in snapshot["latest"]
    assert len(snapshot["recent"]) == 2


def test_context_stack_respects_max_entries() -> None:
    context = ContextStack(max_entries=2)
    context.set("a", 1)
    context.set("b", 2)
    context.set("c", 3)
    assert [entry.key for entry in context.recent(10)] == ["b", "c"]


def test_context_stack_reference_priority_and_fallback() -> None:
    context = ContextStack()
    context.set("last_assistant_answer", "assistant", source="test")
    context.set("clipboard", "clipboard", source="test")
    resolution = context.resolve_reference_request("to", action_label="send")
    assert resolution.value is None
    assert resolution.clarification_needed is True
    assert resolution.clarification_type == "context_choice"
    assert [choice.id for choice in resolution.choices] == ["last_answer", "clipboard"]

    context.set("selected_text", "", source="test")
    assert [choice.id for choice in context.resolve_reference_request("to").choices] == ["last_answer", "clipboard"]

    context.set("selected_text", "selected", source="test")
    assert context.resolve_reference_request("zaznaczony tekst").value == "selected"

    candidates = context.reference_candidates()
    assert candidates[0].key == "selected_text"
