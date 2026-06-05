from __future__ import annotations

import json
from pathlib import Path
import zipfile

from jarvis.backend.action_types import ActionStatus
from jarvis.backend import server
from jarvis.backend.orchestrator import create_runtime


def _write_config(root: Path, allowed: Path) -> None:
    data_dir = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "config.json").write_text(json.dumps({"allowed_folders": [str(allowed)]}), encoding="utf-8")


def _runtime(tmp_path: Path):
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    _write_config(tmp_path, allowed)
    runtime = create_runtime(tmp_path)
    return runtime, allowed


def test_file_manager_allowed_folder_enforcement(tmp_path: Path) -> None:
    runtime, allowed = _runtime(tmp_path)
    outside = tmp_path.parent / f"outside_{tmp_path.name}.txt"
    outside.write_text("outside", encoding="utf-8")

    ok = runtime.broker.execute("files.list_folder", args={"path": str(allowed)})
    blocked = runtime.broker.execute("files.info", args={"path": str(outside)})

    assert ok.status == ActionStatus.SUCCESS
    assert blocked.status == ActionStatus.BLOCKED


def test_file_manager_read_only_tools(tmp_path: Path) -> None:
    runtime, allowed = _runtime(tmp_path)
    file_path = allowed / "config.txt"
    file_path.write_text("hello config", encoding="utf-8")
    large_path = allowed / "large.bin"
    large_path.write_bytes(b"x" * 20)

    listed = runtime.broker.execute("files.list_folder", args={"path": str(allowed)})
    search = runtime.broker.execute("files.search", args={"query": "config", "folder": str(allowed)})
    info = runtime.broker.execute("files.info", args={"path": str(file_path)})
    preview = runtime.broker.execute("files.preview_text", args={"path": str(file_path)})
    large = runtime.broker.execute("files.find_large", args={"folder": str(allowed), "min_bytes": 10})
    recent = runtime.broker.execute("files.find_recent", args={"folder": str(allowed), "days": 1})
    size = runtime.broker.execute("files.folder_size", args={"path": str(allowed)})

    assert listed.status == ActionStatus.SUCCESS
    assert search.data["count"] == 1
    assert info.data["file"]["name"] == "config.txt"
    assert preview.data["preview"] == "hello config"
    assert large.data["count"] >= 1
    assert recent.data["count"] >= 2
    assert size.data["size_bytes"] >= 20


def test_file_manager_create_file_and_folder_are_undoable(tmp_path: Path) -> None:
    runtime, allowed = _runtime(tmp_path)
    runtime.set_mode("ASSIST")
    folder = allowed / "new"
    file_path = folder / "note.txt"

    created_folder = runtime.broker.execute("files.create_folder", args={"path": str(folder)})
    created_file = runtime.broker.execute("files.create_text_file", args={"path": str(file_path), "content": "hello"})

    assert created_folder.status == ActionStatus.SUCCESS
    assert created_file.status == ActionStatus.SUCCESS
    assert file_path.exists()

    undo_file = runtime.undo_last()
    undo_folder = runtime.undo_last()

    assert undo_file["status"] == "SUCCESS"
    assert undo_folder["status"] == "SUCCESS"
    assert not file_path.exists()
    assert not folder.exists()


def test_file_manager_rename_copy_move_zip_backup_and_undo(tmp_path: Path) -> None:
    runtime, allowed = _runtime(tmp_path)
    runtime.set_mode("CONTROL")
    source = allowed / "a.txt"
    source.write_text("hello", encoding="utf-8")

    renamed = allowed / "b.txt"
    rename = runtime.broker.execute(
        "files.rename",
        args={"path": str(source), "new_name": "b.txt"},
        confirmed=True,
        confirmation_kind="voice",
    )
    assert rename.status == ActionStatus.SUCCESS
    assert renamed.exists()
    assert runtime.undo_last()["status"] == "SUCCESS"
    assert source.exists()

    copied = allowed / "copy.txt"
    copy = runtime.broker.execute(
        "files.copy",
        args={"source": str(source), "destination": str(copied)},
        confirmed=True,
        confirmation_kind="voice",
    )
    assert copy.status == ActionStatus.SUCCESS
    assert copied.exists()
    assert runtime.undo_last()["status"] == "SUCCESS"
    assert not copied.exists()

    moved = allowed / "moved.txt"
    move = runtime.broker.execute(
        "files.move",
        args={"source": str(source), "destination": str(moved)},
        confirmed=True,
        confirmation_kind="voice",
    )
    assert move.status == ActionStatus.SUCCESS
    assert moved.exists()
    assert runtime.undo_last()["status"] == "SUCCESS"
    assert source.exists()

    zip_path = allowed / "archive.zip"
    zipped = runtime.broker.execute(
        "files.zip",
        args={"source": str(source), "destination": str(zip_path)},
        confirmed=True,
        confirmation_kind="voice",
    )
    assert zipped.status == ActionStatus.SUCCESS
    assert zip_path.exists()
    with zipfile.ZipFile(zip_path) as archive:
        assert "a.txt" in archive.namelist()
    assert runtime.undo_last()["status"] == "SUCCESS"
    assert not zip_path.exists()

    backup = runtime.broker.execute(
        "files.backup_file",
        args={"path": str(source)},
        confirmed=True,
        confirmation_kind="voice",
    )
    assert backup.status == ActionStatus.SUCCESS
    assert Path(backup.data["path"]).exists()


def test_file_manager_extract_zip_and_organize_dry_run(tmp_path: Path) -> None:
    runtime, allowed = _runtime(tmp_path)
    source = allowed / "inside.txt"
    source.write_text("hello", encoding="utf-8")
    zip_path = allowed / "archive.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.write(source, arcname="inside.txt")
    destination = allowed / "extracted"

    runtime.set_mode("CONTROL")
    extracted = runtime.broker.execute(
        "files.extract_zip",
        args={"source": str(zip_path), "destination": str(destination)},
        confirmed=True,
        confirmation_kind="voice",
    )
    dry_run = runtime.broker.execute("files.organize_simulation", args={"folder": str(allowed), "forbid_delete": True})

    assert extracted.status == ActionStatus.SUCCESS
    assert (destination / "inside.txt").exists()
    assert dry_run.status == ActionStatus.SUCCESS
    assert dry_run.data["dry_run"] is True
    assert source.exists()


def test_file_manager_risky_actions_require_confirmation_and_can_undo(tmp_path: Path) -> None:
    runtime, allowed = _runtime(tmp_path)
    file_path = allowed / "trash.txt"
    file_path.write_text("trash", encoding="utf-8")

    blocked = runtime.broker.execute("files.move_to_recycle_bin", args={"path": str(file_path)})
    assert blocked.status == ActionStatus.BLOCKED

    runtime.set_mode("CONTROL")
    needs_confirmation = runtime.broker.execute("files.move_to_recycle_bin", args={"path": str(file_path)})
    assert needs_confirmation.status == ActionStatus.NEEDS_CONFIRMATION
    assert needs_confirmation.required_confirmation == "popup"

    moved = runtime.broker.execute(
        "files.move_to_recycle_bin",
        args={"path": str(file_path)},
        confirmed=True,
        confirmation_kind="popup",
    )
    assert moved.status == ActionStatus.SUCCESS
    assert not file_path.exists()
    assert Path(moved.data["path"]).exists()
    assert runtime.undo_last()["status"] == "SUCCESS"
    assert file_path.exists()


def test_file_manager_permanent_delete_requires_typed_confirmation(tmp_path: Path) -> None:
    runtime, allowed = _runtime(tmp_path)
    file_path = allowed / "delete.txt"
    file_path.write_text("delete", encoding="utf-8")

    runtime.set_mode("CONTROL")
    blocked = runtime.broker.execute("files.permanent_delete", args={"path": str(file_path)})
    assert blocked.status == ActionStatus.BLOCKED

    runtime.set_mode("ADMIN")
    needs_confirmation = runtime.broker.execute("files.permanent_delete", args={"path": str(file_path)})
    assert needs_confirmation.status == ActionStatus.NEEDS_CONFIRMATION
    assert needs_confirmation.required_confirmation == "typed"

    deleted = runtime.broker.execute(
        "files.permanent_delete",
        args={"path": str(file_path)},
        confirmed=True,
        confirmation_kind="typed",
    )
    assert deleted.status == ActionStatus.SUCCESS
    assert not file_path.exists()


def test_file_manager_blocks_system_and_secret_writes(tmp_path: Path) -> None:
    runtime, allowed = _runtime(tmp_path)
    runtime.set_mode("ASSIST")
    secret = runtime.broker.execute(
        "files.create_text_file",
        args={"path": str(allowed / "secret.txt"), "content": "password=abc123"},
    )
    assert secret.status == ActionStatus.BLOCKED

    runtime.set_mode("ADMIN")
    system_delete = runtime.broker.execute(
        "files.permanent_delete",
        args={"path": r"C:\Windows"},
        confirmed=True,
        confirmation_kind="typed",
    )
    assert system_delete.status == ActionStatus.BLOCKED


def test_file_manager_api_endpoints(tmp_path: Path) -> None:
    runtime, allowed = _runtime(tmp_path)
    (allowed / "config.json").write_text("{}", encoding="utf-8")
    previous = server._runtime
    server._runtime = runtime
    try:
        allowed_payload = server.files_allowed()
        listed = server.files_list(server.FilePathRequest(path=str(allowed)))
        searched = server.files_search(server.FileSearchRequest(query="config", folder=str(allowed)))
        info = server.files_info(server.FilePathRequest(path=str(allowed / "config.json")))
    finally:
        server._runtime = previous

    assert allowed_payload["status"] == "SUCCESS"
    assert listed["status"] == "SUCCESS"
    assert searched["data"]["count"] == 1
    assert info["data"]["file"]["name"] == "config.json"
