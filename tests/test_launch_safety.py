from pathlib import Path

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.safety import LaunchSafetyClass, classify_launch_target


def test_known_and_configured_launch_targets_are_classified_as_low_friction() -> None:
    known = classify_launch_target("discord", known_targets={"discord"}, configured_targets=set())
    configured = classify_launch_target(
        r"C:\Tools\myapp.exe",
        known_targets=set(),
        configured_targets={r"c:\tools\myapp.exe"},
    )
    assert known.safety_class == LaunchSafetyClass.SAFE_KNOWN_APP
    assert known.required_confirmation is None
    assert configured.safety_class == LaunchSafetyClass.CONFIGURED_USER_APP
    assert configured.required_confirmation is None


def test_downloaded_executable_requires_typed_confirmation_before_launch(tmp_path: Path) -> None:
    target = tmp_path / "Downloads" / "unknown.exe"
    target.parent.mkdir()
    target.write_bytes(b"")
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")

    result = runtime.broker.execute("app.launch", args={"app": str(target)})
    assert result.status == ActionStatus.NEEDS_CONFIRMATION
    assert result.required_confirmation == "typed"
    assert result.data["launch_safety"] == LaunchSafetyClass.DOWNLOADED_EXECUTABLE.value

    popup_only = runtime.broker.execute(
        "app.launch",
        args={"app": str(target)},
        confirmed=True,
        confirmation_kind="popup",
    )
    assert popup_only.status == ActionStatus.NEEDS_CONFIRMATION
    assert popup_only.required_confirmation == "typed"


def test_script_launch_requires_typed_confirmation(tmp_path: Path) -> None:
    target = tmp_path / "script.cmd"
    target.write_text("@echo off", encoding="utf-8")
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")

    result = runtime.broker.execute("app.launch", args={"app": str(target)})
    assert result.status == ActionStatus.NEEDS_CONFIRMATION
    assert result.required_confirmation == "typed"
    assert result.data["launch_safety"] == LaunchSafetyClass.SCRIPT_OR_INSTALLER.value


def test_unknown_non_executable_launch_target_offers_learning(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.set_mode("ASSIST")
    result = runtime.broker.execute("app.launch", args={"app": "definitely-not-a-known-app"})
    assert result.status == ActionStatus.NOT_CONFIGURED
    assert "naucz" in result.message
    assert result.data["status"] == "NOT_FOUND"


def test_suspicious_launch_target_is_blocked() -> None:
    decision = classify_launch_target(
        "powershell Set-MpPreference disable defender",
        known_targets=set(),
        configured_targets=set(),
    )
    assert decision.safety_class == LaunchSafetyClass.BLOCKED
    assert decision.allowed is False
