import json
from pathlib import Path

import pytest

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.safety import SensitivityLevel, detect_sensitive_content


def _write_config(root: Path, config: dict[str, object]) -> None:
    data_dir = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "config.json").write_text(json.dumps(config), encoding="utf-8")


def test_sensitive_detector_does_not_overblock_normal_text() -> None:
    finding = detect_sensitive_content("Meeting notes for Friday and a normal project link.")
    assert finding.level == SensitivityLevel.NONE
    assert finding.is_sensitive is False


def test_sensitive_detector_flags_secret_labels_and_long_tokens() -> None:
    severe = detect_sensitive_content("password=correct horse battery staple")
    sensitive = detect_sensitive_content("token " + "A" * 45)
    assert severe.level == SensitivityLevel.SEVERE_SECRET
    assert sensitive.level == SensitivityLevel.SENSITIVE


def test_android_send_text_requires_typed_confirmation_for_secret(tmp_path: Path) -> None:
    shared = tmp_path / "phone_sync"
    shared.mkdir()
    _write_config(tmp_path, {"android": {"syncthing": {"shared_folder": str(shared)}}})
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")

    result = runtime.broker.execute(
        "android.send_text",
        args={"title": "Secret", "message": "password=abc123"},
    )
    assert result.status == ActionStatus.NEEDS_CONFIRMATION
    assert result.required_confirmation == "typed"
    assert result.data["delivery_status"] == "BLOCKED_SENSITIVE"
    assert result.data["sensitivity"] == SensitivityLevel.SEVERE_SECRET.value
    assert list(shared.iterdir()) == []

    popup_only = runtime.broker.execute(
        "android.send_text",
        args={"title": "Secret", "message": "password=abc123"},
        confirmed=True,
        confirmation_kind="popup",
    )
    assert popup_only.status == ActionStatus.NEEDS_CONFIRMATION
    assert popup_only.required_confirmation == "typed"
    assert list(shared.iterdir()) == []

    sent = runtime.broker.execute(
        "android.send_text",
        args={"title": "Secret", "message": "password=abc123"},
        confirmed=True,
        confirmation_kind="typed",
    )
    assert sent.status == ActionStatus.SUCCESS
    assert sent.data["provider"] == "syncthing"
    assert sent.data["delivery_status"] == "QUEUED"
    assert len(list(shared.iterdir())) == 1


def test_android_send_text_allows_normal_text_without_extra_confirmation(tmp_path: Path) -> None:
    shared = tmp_path / "phone_sync"
    shared.mkdir()
    _write_config(tmp_path, {"android": {"syncthing": {"shared_folder": str(shared)}}})
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")

    result = runtime.broker.execute(
        "android.send_text",
        args={"title": "Normal", "message": "Pick up groceries after work."},
    )
    assert result.status == ActionStatus.SUCCESS
    assert result.data["provider"] == "syncthing"
    assert result.data["delivery_status"] == "QUEUED"


def test_android_send_file_checks_text_file_for_secrets(tmp_path: Path) -> None:
    shared = tmp_path / "phone_sync"
    shared.mkdir()
    source = tmp_path / "secret.txt"
    source.write_text("api_key=abc123", encoding="utf-8")
    _write_config(tmp_path, {"android": {"syncthing": {"shared_folder": str(shared)}}})
    runtime = create_runtime(tmp_path)
    runtime.set_mode("CONTROL")

    result = runtime.broker.execute(
        "android.send_file",
        args={"source": str(source)},
        confirmed=True,
        confirmation_kind="voice",
    )
    assert result.status == ActionStatus.NEEDS_CONFIRMATION
    assert result.required_confirmation == "typed"
    assert result.data["delivery_status"] == "BLOCKED_SENSITIVE"
    assert result.data["sensitivity"] == SensitivityLevel.SEVERE_SECRET.value
    assert list(shared.iterdir()) == []


def test_memory_rejects_severe_secret_plaintext(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    with pytest.raises(ValueError):
        runtime.memory.create_note("Secret", "has\u0142o: abc123")
    with pytest.raises(ValueError):
        runtime.memory.create_memory("secret", "Secret", "api_key=abc123")
