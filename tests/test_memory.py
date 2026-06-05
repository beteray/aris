from pathlib import Path

import pytest

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime


def test_memory_crud_and_confidence_updates(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    entry = runtime.memory.create_memory(
        memory_type="preference",
        title="Music",
        content="Prefer quiet focus playlists",
        source="test",
        confidence=0.6,
    )

    assert runtime.memory.read_memory(entry.id) == entry
    updated = runtime.memory.update_memory(entry.id, title="Focus music", content="Prefer instrumental playlists")
    assert updated.title == "Focus music"
    assert updated.content == "Prefer instrumental playlists"

    success = runtime.memory.update_memory_confidence(entry.id, success=True)
    assert success.confidence == pytest.approx(0.65)
    assert success.usage_count == 1

    failure = runtime.memory.update_memory_confidence(entry.id, success=False)
    assert failure.confidence == pytest.approx(0.55)
    assert failure.usage_count == 2

    assert runtime.memory.delete_memory(entry.id) is True
    assert runtime.memory.read_memory(entry.id) is None


def test_alias_memory_persists_to_store(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    entry = runtime.aliases.set_alias("spicy", "project Spicy Lyrics")
    runtime.aliases.load()
    assert entry.alias == "spicy"
    assert runtime.aliases.resolve("spicy") == "project Spicy Lyrics"
    assert runtime.aliases.list_aliases()[0].target == "project Spicy Lyrics"


def test_macro_memory_persists_to_store(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    entry = runtime.macros.set_macro("daily setup", "Discord, Spotify i OBS")
    runtime.macros.load()
    resolved = runtime.macros.resolve("daily setup")
    assert entry.name == "daily setup"
    assert resolved is not None
    assert resolved.expansion == "Discord, Spotify i OBS"


def test_correction_memory_tool_saves_entry(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    result = runtime.broker.execute(
        "memory.correction",
        args={"from": "Disc", "to": "Discord", "last_command": "odpal Disc"},
    )
    assert result.status == ActionStatus.SUCCESS
    memories = runtime.memory.list_memories("correction_memory")
    assert len(memories) == 1
    assert "to=Discord" in memories[0].content


def test_memory_blocks_plaintext_severe_secret_storage(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    with pytest.raises(ValueError):
        runtime.memory.create_note("Secret note", "password=abc123")
    with pytest.raises(ValueError):
        runtime.memory.create_memory("secret", "Secret memory", "token=abc123")
