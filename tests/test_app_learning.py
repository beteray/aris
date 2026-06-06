from __future__ import annotations

from pathlib import Path

import pytest

from jarvis.backend.app_discovery import AppRegistry
from jarvis.backend.app_learning import AppLearning


def test_manual_path_teach_persists_and_alias_resolves(tmp_path: Path) -> None:
    executable = tmp_path / "MyTool.exe"
    executable.write_bytes(b"fake")
    registry = AppRegistry(tmp_path / "app_registry.json", tmp_path / "app_aliases.json")
    learning = AppLearning(registry)

    entry = learning.teach_path(str(executable), name="My Tool", aliases=["tool"], user_approved=True)
    learning.add_alias(entry.app_id, "narzędzie")
    reloaded = AppRegistry(tmp_path / "app_registry.json", tmp_path / "app_aliases.json")

    assert reloaded.find("tool")[0].user_approved is True
    assert reloaded.find("narzędzie")[0].launch_methods[0].path == str(executable)


def test_active_process_teach_is_not_trusted_automatically(tmp_path: Path) -> None:
    executable = tmp_path / "CapCut.exe"
    executable.write_bytes(b"fake")
    registry = AppRegistry(tmp_path / "app_registry.json", tmp_path / "app_aliases.json")
    learning = AppLearning(
        registry,
        active_window_provider=lambda: {
            "title": "CapCut - project",
            "process_name": "CapCut.exe",
            "exe": str(executable),
            "pid": 123,
        },
    )

    result = learning.teach_active(name="CapCut")

    assert result["status"] == "LEARNED"
    assert registry.find("CapCut")[0].user_approved is False
    assert registry.find("CapCut")[0].source == "taught"


def test_scripts_require_explicit_approval_before_learning(tmp_path: Path) -> None:
    script = tmp_path / "unsafe.cmd"
    script.write_text("@echo off", encoding="utf-8")
    learning = AppLearning(AppRegistry(tmp_path / "app_registry.json", tmp_path / "app_aliases.json"))

    with pytest.raises(ValueError):
        learning.teach_path(str(script), name="Unsafe", user_approved=False)
