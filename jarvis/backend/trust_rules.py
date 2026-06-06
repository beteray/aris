from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jarvis.backend.logger import JsonlLogger
from jarvis.backend.status import FeatureStatus, HealthCheck


RULES = {"always_allow", "always_ask", "never_allow"}

DEFAULT_TRUST_STATE: dict[str, Any] = {
    "version": 1,
    "autopilot_enabled": False,
    "privacy_mode": True,
    "always_allow": [],
    "always_ask": [
        "screen.screenshot_request",
        "files.permanent_delete",
    ],
    "never_allow": [
        "credentials.steal",
        "security.disable",
        "shell.hidden_persistence",
    ],
}


class TrustRulesStore:
    def __init__(self, path: Path, logger: JsonlLogger | None = None) -> None:
        self.path = path
        self.logger = logger
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._save(dict(DEFAULT_TRUST_STATE))

    def snapshot(self) -> dict[str, Any]:
        return self._load()

    def rule_for(self, tool_name: str) -> str | None:
        state = self._load()
        for rule in ["never_allow", "always_ask", "always_allow"]:
            if tool_name in state.get(rule, []):
                return rule
        return None

    def set_rule(self, tool_name: str, rule: str) -> dict[str, Any]:
        clean_tool = tool_name.strip()
        clean_rule = rule.strip().lower()
        if not clean_tool:
            raise ValueError("Tool name cannot be empty.")
        if clean_rule not in RULES:
            raise ValueError(f"Unknown trust rule: {rule}")
        state = self._load()
        for name in RULES:
            state[name] = [item for item in state.get(name, []) if item != clean_tool]
        state[clean_rule].append(clean_tool)
        state[clean_rule] = sorted(set(state[clean_rule]))
        self._save(state)
        self._log("trust_rule_set", {"tool_name": clean_tool, "rule": clean_rule})
        return state

    def remove_rule(self, tool_name: str) -> dict[str, Any]:
        clean_tool = tool_name.strip()
        state = self._load()
        for name in RULES:
            state[name] = [item for item in state.get(name, []) if item != clean_tool]
        self._save(state)
        self._log("trust_rule_removed", {"tool_name": clean_tool})
        return state

    def set_autopilot_enabled(self, enabled: bool) -> dict[str, Any]:
        state = self._load()
        state["autopilot_enabled"] = bool(enabled)
        self._save(state)
        self._log("autopilot_enabled_set", {"enabled": bool(enabled)})
        return state

    def set_privacy_mode(self, enabled: bool) -> dict[str, Any]:
        state = self._load()
        state["privacy_mode"] = bool(enabled)
        self._save(state)
        self._log("privacy_mode_set", {"enabled": bool(enabled)})
        return state

    def health_check(self) -> HealthCheck:
        state = self._load()
        return HealthCheck(
            name="trust_rules",
            status=FeatureStatus.WORKING,
            message="Visible local Trust Rules are loaded.",
            details={
                "path": str(self.path),
                "autopilot_enabled": state["autopilot_enabled"],
                "privacy_mode": state["privacy_mode"],
                "rule_counts": {name: len(state[name]) for name in sorted(RULES)},
            },
        )

    def _load(self) -> dict[str, Any]:
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8") or "{}")
        except json.JSONDecodeError:
            loaded = {}
        if not isinstance(loaded, dict):
            loaded = {}
        state = dict(DEFAULT_TRUST_STATE)
        state.update(loaded)
        for rule in RULES:
            values = state.get(rule, [])
            state[rule] = sorted({str(item) for item in values}) if isinstance(values, list) else []
        state["autopilot_enabled"] = bool(state.get("autopilot_enabled", False))
        state["privacy_mode"] = bool(state.get("privacy_mode", True))
        return state

    def _save(self, state: dict[str, Any]) -> None:
        self.path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

    def _log(self, event: str, payload: dict[str, Any]) -> None:
        if self.logger is not None:
            self.logger.memory({"event": event, **payload})
