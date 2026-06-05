from jarvis.backend.permissions import (
    PermissionMode,
    RiskLevel,
    evaluate_permission,
)


def test_read_only_allowed_in_safe_mode() -> None:
    decision = evaluate_permission(
        current_mode=PermissionMode.SAFE,
        tool_required_mode=PermissionMode.SAFE,
        risk=RiskLevel.READ_ONLY,
    )
    assert decision.allowed is True


def test_low_risk_requires_assist_mode() -> None:
    decision = evaluate_permission(
        current_mode=PermissionMode.SAFE,
        tool_required_mode=PermissionMode.ASSIST,
        risk=RiskLevel.LOW_RISK,
    )
    assert decision.allowed is False
    assert decision.requires_confirmation is False
    assert decision.required_mode == PermissionMode.ASSIST


def test_medium_risk_requires_confirmation() -> None:
    decision = evaluate_permission(
        current_mode=PermissionMode.CONTROL,
        tool_required_mode=PermissionMode.CONTROL,
        risk=RiskLevel.MEDIUM_RISK,
    )
    assert decision.allowed is False
    assert decision.requires_confirmation is True
    assert decision.required_confirmation == "voice"


def test_critical_risk_requires_typed_confirmation() -> None:
    without_typed = evaluate_permission(
        current_mode=PermissionMode.ADMIN,
        tool_required_mode=PermissionMode.ADMIN,
        risk=RiskLevel.CRITICAL_RISK,
        confirmed=True,
        confirmation_kind="popup",
    )
    with_typed = evaluate_permission(
        current_mode=PermissionMode.ADMIN,
        tool_required_mode=PermissionMode.ADMIN,
        risk=RiskLevel.CRITICAL_RISK,
        confirmed=True,
        confirmation_kind="typed",
    )
    assert without_typed.allowed is False
    assert with_typed.allowed is True


def test_blocked_risk_never_allowed() -> None:
    decision = evaluate_permission(
        current_mode=PermissionMode.ADMIN,
        tool_required_mode=PermissionMode.ADMIN,
        risk=RiskLevel.BLOCKED,
        confirmed=True,
        confirmation_kind="typed",
    )
    assert decision.allowed is False
    assert decision.requires_confirmation is False
