from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus
from tools.check_phase1 import run_phase1_checks
from tools.check_phase2 import run_phase2_checks
from tools.check_phase3 import run_phase3_checks
from tools.check_phase4 import run_phase4_checks
from tools.check_phase5 import run_phase5_checks
from tools.check_phase6 import run_phase6_checks


PHASE7_TOOLS = {
    "voice.status",
    "plugins.list",
    "plugins.set_enabled",
    "plugins.health",
    "future_modes.status",
}


@dataclass
class Phase7Check:
    name: str
    passed: bool
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": "PASS" if self.passed else "FAIL",
            "message": self.message,
            "details": self.details,
        }


def _record(results: list[Phase7Check], name: str, passed: bool, message: str, **details: Any) -> None:
    results.append(Phase7Check(name=name, passed=passed, message=message, details=details))


def _new_runtime_root() -> tempfile.TemporaryDirectory[str]:
    return tempfile.TemporaryDirectory(prefix="jarvis_phase7_")


def _write_plugin(root: Path, name: str = "test_phase7_plugin", enabled: bool = True) -> None:
    plugin_dir = root / "jarvis" / "plugins" / name
    plugin_dir.mkdir(parents=True, exist_ok=True)
    (plugin_dir / "plugin.json").write_text(
        json.dumps(
            {
                "name": name,
                "version": "0.7.0",
                "description": "Phase 7 test manifest only.",
                "enabled": enabled,
                "tools": ["system.status"],
                "risk_levels": {"system.status": "READ_ONLY"},
                "permissions": {"system.status": "SAFE"},
            }
        ),
        encoding="utf-8",
    )


def _check_previous_phases(root: Path, results: list[Phase7Check], include_previous: bool) -> None:
    if not include_previous:
        _record(results, "phase7_previous_phase_regression", True, "Previous phase regression checks skipped by flag.")
        return
    failures = {
        "phase1": [item.to_dict() for item in run_phase1_checks(root, live_ai=False, gui=False) if not item.passed],
        "phase2": [item.to_dict() for item in run_phase2_checks(root) if not item.passed],
        "phase3": [item.to_dict() for item in run_phase3_checks(root, include_previous=False) if not item.passed],
        "phase4": [item.to_dict() for item in run_phase4_checks(root, include_previous=False) if not item.passed],
        "phase5": [item.to_dict() for item in run_phase5_checks(root, include_previous=False) if not item.passed],
        "phase6": [item.to_dict() for item in run_phase6_checks(root, include_previous=False) if not item.passed],
    }
    _record(
        results,
        "phase7_previous_phase_regression",
        not any(failures.values()),
        "Phase 1 through Phase 6 still pass." if not any(failures.values()) else "Previous phase regression check failed.",
        failures=failures,
    )


def _check_registry_and_voice_health(results: list[Phase7Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        missing_tools = sorted(PHASE7_TOOLS - runtime.tools.names())
        checks = {check.name: check.to_dict() for check in runtime.health_monitor.run_checks().checks}
        voice_input = checks.get("voice_input", {})
        voice_output = checks.get("voice_output", {})
        _record(
            results,
            "phase7_registry_and_voice_health",
            not missing_tools
            and voice_input.get("status") == FeatureStatus.NOT_CONFIGURED.value
            and voice_output.get("status") == FeatureStatus.NOT_CONFIGURED.value
            and "wake_word_status" in voice_input.get("details", {})
            and "tts_config_status" in voice_output.get("details", {}),
            "Phase 7 tools are registered and voice health exposes STT/TTS/audio/wake-word details honestly.",
            missing_tools=missing_tools,
            voice_input=voice_input,
            voice_output=voice_output,
        )


def _check_voice_and_future_status(results: list[Phase7Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        voice = runtime.broker.execute("voice.status")
        future = runtime.broker.execute("future_modes.status")
        _record(
            results,
            "phase7_voice_and_future_status",
            voice.status == ActionStatus.SUCCESS
            and voice.data.get("voice_modes") == ["SHORT", "NORMAL", "DETAILED", "SILENT"]
            and voice.data.get("wake_word", {}).get("status") == FeatureStatus.NOT_CONFIGURED.value
            and voice.data.get("interruption_handler", {}).get("status") == FeatureStatus.PARTIAL.value
            and future.status == ActionStatus.SUCCESS
            and future.data.get("cloud_boost", {}).get("status") == FeatureStatus.DISABLED.value
            and future.data.get("experimental_shell_mode", {}).get("status") == FeatureStatus.DISABLED.value
            and future.verification.get("shell_mode_enabled") is False,
            "Voice status and future-mode statuses are explicit and do not enable wake word, shell mode, or cloud boost.",
            voice=voice.to_dict(),
            future=future.to_dict(),
        )


def _check_plugin_state(results: list[Phase7Check]) -> None:
    with _new_runtime_root() as tmp:
        root = Path(tmp)
        _write_plugin(root)
        runtime = create_runtime(root)
        listed = runtime.broker.execute("plugins.list")
        health_before = runtime.broker.execute("plugins.health")
        blocked = runtime.broker.execute("plugins.set_enabled", args={"name": "test_phase7_plugin", "enabled": False})
        runtime.set_mode("ASSIST")
        disabled = runtime.broker.execute(
            "plugins.set_enabled",
            args={"name": "test_phase7_plugin", "enabled": False},
        )
        health_after = runtime.broker.execute("plugins.health")
        state_path = root / "data" / "plugins.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        reloaded = create_runtime(root)
        relisted = reloaded.broker.execute("plugins.list")
        plugin_after = next(
            item for item in relisted.data.get("plugins", []) if item.get("name") == "test_phase7_plugin"
        )
        disabled_health = next(
            item for item in health_after.data.get("checks", []) if item.get("name") == "plugin:test_phase7_plugin"
        )
        _record(
            results,
            "phase7_plugin_state",
            listed.status == ActionStatus.SUCCESS
            and listed.data.get("code_loaded") is False
            and health_before.status == ActionStatus.SUCCESS
            and blocked.status == ActionStatus.BLOCKED
            and disabled.status == ActionStatus.SUCCESS
            and state["test_phase7_plugin"]["enabled"] is False
            and plugin_after["enabled"] is False
            and plugin_after["code_loaded"] is False
            and disabled_health["status"] == FeatureStatus.DISABLED.value,
            "Plugin enablement is broker-gated, persisted in data/plugins.json, and manifests are inspected without code loading.",
            listed=listed.to_dict(),
            health_before=health_before.to_dict(),
            blocked=blocked.to_dict(),
            disabled=disabled.to_dict(),
            health_after=health_after.to_dict(),
            state_path=str(state_path),
            relisted=relisted.to_dict(),
        )


def run_phase7_checks(root: Path, include_previous: bool = True) -> list[Phase7Check]:
    results: list[Phase7Check] = []
    _check_previous_phases(root, results, include_previous=include_previous)
    _check_registry_and_voice_health(results)
    _check_voice_and_future_status(results)
    _check_plugin_state(results)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Jarvis Phase 7 voice/plugin acceptance checks.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of a text table.")
    parser.add_argument("--skip-previous", action="store_true", help="Skip Phase 1/2/3/4/5/6 regression checks.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    results = run_phase7_checks(root, include_previous=not args.skip_previous)
    failed = [item for item in results if not item.passed]
    payload = {
        "phase": "Phase 7",
        "overall_status": "PASS" if not failed else "FAIL",
        "passed": len(results) - len(failed),
        "total": len(results),
        "checks": [item.to_dict() for item in results],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis Phase 7 acceptance: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for item in results:
            marker = "PASS" if item.passed else "FAIL"
            print(f"[{marker}] {item.name}: {item.message}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
