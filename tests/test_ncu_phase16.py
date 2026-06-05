from pathlib import Path

from jarvis.backend.orchestrator import create_runtime


def test_messy_save_then_send_chain(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("last_assistant_answer", "Answer text", source="test")

    parsed = runtime.ncu.parse("Jarvis we\u017a no zapisz to i potem wy\u015blij na telefon")

    assert [action.tool_name for action in parsed.actions] == ["notes.create", "android.send_text"]
    assert parsed.actions[0].args["content"] == "Answer text"
    assert parsed.actions[1].args["message"] == "Answer text"


def test_messy_open_multiple_known_apps(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)

    parsed = runtime.ncu.parse("ej jarvis odpal mi dc i spotka")

    assert [action.intent for action in parsed.actions] == ["launch_app_connector", "launch_app_connector"]
    assert [action.target for action in parsed.actions] == ["Discord", "Spotify"]
    assert [action.args["connector_id"] for action in parsed.actions] == ["discord", "spotify"]


def test_negative_close_only_target(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)

    parsed = runtime.ncu.parse("dobra jarvis nie zamykaj discorda tylko fortnite")

    assert parsed.actions[0].intent == "close_app"
    assert parsed.actions[0].target == "Fortnite"
    assert parsed.actions[0].implemented is False
    assert parsed.actions[0].args["exceptions"] == [{"type": "keep_app_open", "target": "Discord"}]


def test_second_search_result_to_phone(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set(
        "last_search_results",
        [
            {"title": "First", "url": "https://one.example"},
            {"title": "Second", "url": "https://two.example"},
        ],
        source="test",
    )

    parsed = runtime.ncu.parse("jarvis ten drugi wynik daj na telefon")

    assert parsed.actions[0].tool_name == "android.send_text"
    assert parsed.actions[0].args["message"] == "https://two.example"


def test_messy_save_as_note_reference(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("last_assistant_answer", "Note me", source="test")

    parsed = runtime.ncu.parse("we\u017a mi to zapisz jako notatk\u0119")

    assert parsed.actions[0].tool_name == "notes.create"
    assert parsed.actions[0].args["content"] == "Note me"


def test_natural_correction_with_a_nie_phrase(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("last_user_command", "odpal spotify", source="test")

    parsed = runtime.ncu.parse("nie no, chodzi\u0142o mi o youtube a nie spotify")

    assert parsed.goal == "correction"
    assert parsed.actions[0].args["from"] == "spotify"
    assert parsed.actions[0].args["to"] == "youtube"


def test_open_current_project_in_vscode(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("current_project", str(tmp_path), source="test")

    parsed = runtime.ncu.parse("odpal projekt jarvisa w vscode")

    assert parsed.actions[0].tool_name == "vscode.open_path"
    assert parsed.actions[0].args["path"] == str(tmp_path)


def test_send_last_answer_to_android(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("last_assistant_answer", "Answer text", source="test")

    parsed = runtime.ncu.parse("wy\u015blij ostatni\u0105 odpowied\u017a na androida")

    assert parsed.actions[0].tool_name == "android.send_text"
    assert parsed.actions[0].args["message"] == "Answer text"


def test_repeat_and_cancel_are_recognized_but_not_implemented(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)

    repeat = runtime.ncu.parse("zr\u00f3b to samo co przed chwil\u0105")
    cancel = runtime.ncu.parse("anuluj reszt\u0119")

    assert repeat.actions[0].intent == "repeat_last_action"
    assert repeat.actions[0].implemented is False
    assert cancel.actions[0].intent == "cancel_remaining"
    assert cancel.actions[0].implemented is False
