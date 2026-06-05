from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class LaunchSafetyClass(str, Enum):
    SAFE_KNOWN_APP = "SAFE_KNOWN_APP"
    CONFIGURED_USER_APP = "CONFIGURED_USER_APP"
    UNKNOWN_EXE = "UNKNOWN_EXE"
    DOWNLOADED_EXECUTABLE = "DOWNLOADED_EXECUTABLE"
    SCRIPT_OR_INSTALLER = "SCRIPT_OR_INSTALLER"
    BLOCKED = "BLOCKED"


@dataclass(frozen=True)
class LaunchSafetyDecision:
    safety_class: LaunchSafetyClass
    allowed: bool
    required_confirmation: str | None
    reason: str


EXECUTABLE_EXTENSIONS = {".exe", ".bat", ".cmd", ".ps1", ".msi"}
SCRIPT_EXTENSIONS = {".bat", ".cmd", ".ps1", ".msi"}
BLOCKED_LAUNCH_PATTERNS = [
    "disable firewall",
    "disable antivirus",
    "disable defender",
    "set-mppreference",
    "reg add",
    "bypass",
    "credential",
    "password dump",
    "cookies",
    "hidden persistence",
]


def classify_launch_target(app_name: str, known_targets: set[str], configured_targets: set[str]) -> LaunchSafetyDecision:
    raw = app_name.strip()
    normalized = raw.lower()
    if not raw:
        return LaunchSafetyDecision(LaunchSafetyClass.BLOCKED, False, None, "Launch target is empty.")
    if any(pattern in normalized for pattern in BLOCKED_LAUNCH_PATTERNS):
        return LaunchSafetyDecision(
            LaunchSafetyClass.BLOCKED,
            False,
            None,
            "Launch target matches a blocked security-sensitive pattern.",
        )
    if normalized in known_targets:
        return LaunchSafetyDecision(
            LaunchSafetyClass.SAFE_KNOWN_APP,
            True,
            None,
            "Target is a known safe app or connector.",
        )
    if normalized in configured_targets:
        return LaunchSafetyDecision(
            LaunchSafetyClass.CONFIGURED_USER_APP,
            True,
            None,
            "Target was explicitly configured by the user.",
        )

    expanded = Path(os.path.expandvars(raw)).expanduser()
    suffix = expanded.suffix.lower()
    if suffix in EXECUTABLE_EXTENSIONS:
        path_parts = {part.lower() for part in expanded.parts}
        if suffix in SCRIPT_EXTENSIONS:
            return LaunchSafetyDecision(
                LaunchSafetyClass.SCRIPT_OR_INSTALLER,
                True,
                "typed",
                "Scripts and installers require typed confirmation.",
            )
        if "downloads" in path_parts or "pobrane" in path_parts:
            return LaunchSafetyDecision(
                LaunchSafetyClass.DOWNLOADED_EXECUTABLE,
                True,
                "typed",
                "Downloaded executables require typed confirmation.",
            )
        return LaunchSafetyDecision(
            LaunchSafetyClass.UNKNOWN_EXE,
            True,
            "popup",
            "Unknown executables require visible confirmation.",
        )

    return LaunchSafetyDecision(
        LaunchSafetyClass.UNKNOWN_EXE,
        False,
        None,
        "Target is not a known connector, configured app, or approved command.",
    )


class SensitivityLevel(str, Enum):
    NONE = "NONE"
    SENSITIVE = "SENSITIVE"
    SEVERE_SECRET = "SEVERE_SECRET"


@dataclass(frozen=True)
class SensitiveContentFinding:
    level: SensitivityLevel
    reasons: list[str] = field(default_factory=list)

    @property
    def is_sensitive(self) -> bool:
        return self.level != SensitivityLevel.NONE


SENSITIVE_PATTERNS: list[tuple[str, str, SensitivityLevel]] = [
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key", SensitivityLevel.SEVERE_SECRET),
    (r"\b(password|hasło|haslo|token|api[_-]?key|secret|cookie|recovery[_ -]?key)\s*[:=]", "secret label", SensitivityLevel.SEVERE_SECRET),
    (r"\b(sk-[A-Za-z0-9_\-]{20,})\b", "api key shape", SensitivityLevel.SEVERE_SECRET),
    (r"\b[A-Za-z0-9_\-]{40,}\b", "long secret-looking string", SensitivityLevel.SENSITIVE),
    (r"\b(?:\d[ -]*?){13,19}\b", "credit-card-like number", SensitivityLevel.SENSITIVE),
]


def detect_sensitive_content(text: str) -> SensitiveContentFinding:
    reasons: list[str] = []
    highest = SensitivityLevel.NONE
    for pattern, reason, level in SENSITIVE_PATTERNS:
        if re.search(pattern, text, flags=re.IGNORECASE):
            reasons.append(reason)
            if level == SensitivityLevel.SEVERE_SECRET:
                highest = SensitivityLevel.SEVERE_SECRET
            elif highest == SensitivityLevel.NONE:
                highest = SensitivityLevel.SENSITIVE
    return SensitiveContentFinding(level=highest, reasons=reasons)
