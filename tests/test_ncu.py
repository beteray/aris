from pathlib import Path

from jarvis.backend.orchestrator import create_runtime


def test_ncu_parses_multi_intent_with_unsupported_close(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    parsed = runtime.ncu.parse("Jarvis we\u017a mo\u017ce odpal mi discorda o i jeszcze wy\u0142\u0105cz fortnite")
    assert parsed.goal == "multi_action"
    assert [action.intent for action in parsed.actions] == ["launch_app_connector", "close_app"]
    assert parsed.actions[0].tool_name == "app_connector.launch"
    assert parsed.actions[0].target == "Discord"
    assert parsed.actions[0].args == {"connector_id": "discord"}
    assert parsed.actions[1].implemented is False
    assert parsed.actions[1].requires_confirmation is True


def test_ncu_resolves_aliases(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.aliases.set_alias("dc", "Discord")
    parsed = runtime.ncu.parse("otw\u00f3rz dc")
    assert parsed.actions[0].target == "Discord"
    assert parsed.actions[0].tool_name == "app_connector.launch"
    assert parsed.actions[0].args == {"connector_id": "discord"}


def test_ncu_creates_macro_from_learning_sentence(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    parsed = runtime.ncu.parse("Jak m\u00f3wi\u0119 odpal setup, chodzi mi o Discord, Spotify i OBS")
    assert parsed.goal == "set_macro"
    assert parsed.actions[0].tool_name == "macros.set"
    assert parsed.actions[0].args["name"] == "odpal setup"
    assert parsed.actions[0].args["expansion"] == "Discord, Spotify i OBS"


def test_ncu_expands_macro_to_open_apps(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.macros.set_macro("odpal setup", "Discord, Spotify i OBS")
    parsed = runtime.ncu.parse("odpal setup")
    assert parsed.macro_expanded_from == "odpal setup"
    assert [action.intent for action in parsed.actions] == [
        "launch_app_connector",
        "launch_app_connector",
        "launch_app_connector",
    ]
    assert [action.target for action in parsed.actions] == ["Discord", "Spotify", "OBS"]


def test_ncu_asks_for_context_when_reference_missing(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    parsed = runtime.ncu.parse("zapisz to")
    assert parsed.clarification_needed is True
    assert "schowek" in str(parsed.clarification_question)


def test_ncu_uses_context_for_reference_note(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("last_assistant_answer", "Tre\u015b\u0107 do zapisania", source="test")
    parsed = runtime.ncu.parse("zapisz to")
    assert parsed.clarification_needed is False
    assert parsed.actions[0].tool_name == "notes.create"
    assert parsed.actions[0].args["content"] == "Tre\u015b\u0107 do zapisania"


def test_ncu_routes_phone_status_and_scrcpy(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    status = runtime.ncu.parse("sprawd\u017a czy telefon jest po\u0142\u0105czony")
    screen = runtime.ncu.parse("poka\u017c ekran telefonu")
    assert status.actions[0].tool_name == "android.status"
    assert screen.actions[0].tool_name == "android.scrcpy_launch"
    assert screen.actions[0].requires_confirmation is True


def test_ncu_strips_wake_prefix_for_alias_learning(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    commands = [
        "jak m\u00f3wi\u0119 spicy, chodzi mi o projekt Spicy Lyrics",
        "Jarvis, jak m\u00f3wi\u0119 spicy, chodzi mi o projekt Spicy Lyrics",
        "Hej Jarvis, jak m\u00f3wi\u0119 spicy, chodzi mi o projekt Spicy Lyrics",
        "ej Jarvis, jak m\u00f3wi\u0119 spicy, chodzi mi o projekt Spicy Lyrics",
        "dobra Jarvis, jak m\u00f3wi\u0119 spicy, chodzi mi o projekt Spicy Lyrics",
        "Jarvis we\u017a jak m\u00f3wi\u0119 spicy, chodzi mi o projekt Spicy Lyrics",
    ]
    for command in commands:
        parsed = runtime.ncu.parse(command)
        assert parsed.goal == "set_alias"
        assert parsed.actions[0].args == {"alias": "spicy", "target": "projekt Spicy Lyrics"}


def test_ncu_save_and_send_uses_last_assistant_answer(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("last_assistant_answer", "Answer to keep", source="test")
    parsed = runtime.ncu.parse("Zapisz to i wy\u015blij mi na telefon")
    assert parsed.clarification_needed is False
    assert [action.tool_name for action in parsed.actions] == ["notes.create", "android.send_text"]
    assert parsed.actions[0].args["content"] == "Answer to keep"
    assert parsed.actions[1].args["message"] == "Answer to keep"


def test_ncu_save_and_send_uses_clipboard_context(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("clipboard", "Clipboard text", source="test")
    parsed = runtime.ncu.parse("Zapisz to i wy\u015blij mi na telefon")
    assert parsed.clarification_needed is False
    assert parsed.actions[0].args["content"] == "Clipboard text"
    assert parsed.actions[1].args["message"] == "Clipboard text"


def test_ncu_save_and_send_falls_back_when_selected_text_empty(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("selected_text", "", source="test")
    runtime.context_stack.set("clipboard", "Fallback clipboard", source="test")
    parsed = runtime.ncu.parse("Zapisz to i wy\u015blij mi na telefon")
    assert parsed.clarification_needed is False
    assert parsed.actions[0].args["content"] == "Fallback clipboard"
    assert parsed.actions[1].args["message"] == "Fallback clipboard"


def test_ncu_save_and_send_asks_when_reference_missing(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    parsed = runtime.ncu.parse("Zapisz to i wy\u015blij mi na telefon")
    assert parsed.clarification_needed is True
    assert "ostatni" in str(parsed.clarification_question)
    assert "schowek" in str(parsed.clarification_question)


def test_ncu_parses_keep_open_exception(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    parsed = runtime.ncu.parse("Tryb grania, ale nie zamykaj Discorda")
    assert [action.intent for action in parsed.actions] == ["gaming_mode_plan", "keep_app_open"]
    assert parsed.actions[0].implemented is True
    assert parsed.actions[0].tool_name == "mode.gaming.plan"
    assert parsed.actions[0].args["exceptions"] == [{"type": "keep_app_open", "target": "Discord"}]
    assert parsed.actions[1].args["exception"] == {"type": "keep_app_open", "target": "Discord"}


def test_ncu_parses_forbid_delete_exception(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    parsed = runtime.ncu.parse("Ogarnij pobrane, ale nic nie usuwaj")
    assert [action.intent for action in parsed.actions] == ["organize_downloads_simulation", "forbid_delete"]
    assert parsed.actions[0].implemented is True
    assert parsed.actions[0].tool_name == "files.organize_simulation"
    assert parsed.actions[0].args["simulation"] is True
    assert parsed.actions[0].args["forbid_delete"] is True
    assert parsed.actions[0].args["exceptions"] == [{"type": "forbid_delete", "target": "Downloads"}]
    assert parsed.actions[1].target == "Downloads"


def test_ncu_parses_plain_without_delete_exception(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    parsed = runtime.ncu.parse("Ogarnij pobrane bez usuwania")
    assert [action.intent for action in parsed.actions] == ["organize_downloads_simulation", "forbid_delete"]
    assert parsed.actions[0].args["forbid_delete"] is True
    assert parsed.actions[1].target == "Downloads"


def test_ncu_parses_safe_file_manager_commands(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)

    search = runtime.ncu.parse("Jarvis, znajdz plik config")
    large = runtime.ncu.parse("Pokaz duze pliki w Pobrane")
    open_project = runtime.ncu.parse("Otworz folder projektu Jarvisa")
    backup_project = runtime.ncu.parse("Zrob backup projektu Jarvisa")
    zip_project = runtime.ncu.parse("Spakuj projekt Jarvisa do ZIP")

    assert search.actions[0].tool_name == "files.search"
    assert search.actions[0].args["query"] == "config"
    assert large.actions[0].tool_name == "files.find_large"
    assert large.actions[0].args["folder"] == "downloads"
    assert open_project.actions[0].tool_name == "files.open_folder"
    assert backup_project.actions[0].tool_name == "files.backup_folder"
    assert zip_project.actions[0].tool_name == "files.zip"


def test_ncu_parses_forbid_volume_exception(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    parsed = runtime.ncu.parse("Odpal Spotify, ale nie zmieniaj g\u0142o\u015bno\u015bci")
    assert [action.intent for action in parsed.actions] == ["launch_app_connector", "forbid_volume_changes"]
    assert parsed.actions[0].tool_name == "app_connector.launch"
    assert parsed.actions[0].args["forbid_volume_changes"] is True


def test_ncu_parses_corrections_with_last_command(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.context_stack.set("last_user_command", "odpal Disc", source="test")
    cases = [
        ("Nie, chodzi\u0142o mi o Discorda", "", "Discord"),
        ("Nie folder Disc, tylko Discord", "folder Disc", "Discord"),
        ("Nie Spotify, YouTube", "Spotify", "YouTube"),
    ]
    for command, from_value, to_value in cases:
        parsed = runtime.ncu.parse(command)
        assert parsed.goal == "correction"
        assert parsed.actions[0].tool_name == "memory.correction"
        assert parsed.actions[0].args["from"] == from_value
        assert parsed.actions[0].args["to"] == to_value
        assert parsed.actions[0].args["last_command"] == "odpal Disc"


def test_ncu_correction_asks_without_last_command(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    parsed = runtime.ncu.parse("Nie, chodzi\u0142o mi o Discorda")
    assert parsed.clarification_needed is True
    assert parsed.actions == []
