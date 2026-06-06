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


@dataclass
class SetupCheck:
    name: str
    passed: bool
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "message": self.message, "details": self.details}


def _record(results: list[SetupCheck], name: str, passed: bool, message: str, **details: Any) -> None:
    results.append(SetupCheck(name, passed, message, details))


def run_setup_checks(root: Path) -> list[SetupCheck]:
    results: list[SetupCheck] = []
    with tempfile.TemporaryDirectory(prefix="jarvis_setup_check_") as tmp:
        runtime = create_runtime(Path(tmp))
        status = runtime.broker.execute("setup.status")
        components = status.data.get("components", {})
        required = {
            "git", "python", "venv", "ollama", "ollama_models", "faster_whisper_cli", "piper_tts",
            "microphone", "output_audio", "searxng", "ntfy", "localsend", "syncthing", "kde_connect",
            "adb", "scrcpy", "playwright",
            "ollama_server", "default_chat_model", "coding_model", "fallback_model",
            "smart_home", "android_bridge", "app_connectors",
        }
        _record(
            results,
            "setup_detection",
            status.status == ActionStatus.SUCCESS and required.issubset(components) and status.data.get("installs_silently") is False,
            "Setup Assistant detects required local components without installing.",
            status=status.to_dict(),
        )
        _record(
            results,
            "setup_prioritized_recommendations",
            bool(status.data.get("next_step"))
            and isinstance(status.data.get("recommendations"), list)
            and [item["priority"] for item in status.data["recommendations"]]
            == sorted(item["priority"] for item in status.data["recommendations"]),
            "Setup Assistant returns a clean prioritized next-step list.",
            next_step=status.data.get("next_step"),
            recommendations=status.data.get("recommendations"),
        )
        plans = {
            category: runtime.broker.execute("setup.plan", args={"category": category})
            for category in ["all", "voice", "models", "android", "search"]
        }
        _record(
            results,
            "setup_plans_do_not_execute",
            all(result.status == ActionStatus.SUCCESS and result.data.get("will_execute") is False for result in plans.values())
            and all(
                step.get("requires_confirmation") is True and step.get("will_execute") is False
                for result in plans.values()
                for step in result.data.get("steps", [])
            ),
            "Setup plans show commands/instructions and never execute silently.",
            plans={name: result.to_dict() for name, result in plans.items()},
        )
        repair = runtime.broker.execute("self_repair.plan")
        ncu = {
            "repair": runtime.ncu.parse("Jarvis, napraw siebie"),
            "voice": runtime.ncu.parse("Jarvis, skonfiguruj glos"),
            "models": runtime.ncu.parse("Jarvis, ogarnij modele"),
            "phone": runtime.ncu.parse("Jarvis, ogarnij telefon"),
            "missing": runtime.ncu.parse("Jarvis, sprawdz czego brakuje"),
        }
        expected = ["self_repair.plan", "setup.plan", "setup.plan", "setup.plan", "setup.status"]
        actual = [parsed.actions[0].tool_name if parsed.actions else None for parsed in ncu.values()]
        _record(
            results,
            "setup_self_repair_and_ncu",
            repair.status == ActionStatus.SUCCESS
            and repair.data.get("will_execute") is False
            and repair.verification.get("installs_silently") is False
            and actual == expected,
            "Self-Repair is diagnosis/plan only and required Polish commands route to setup tools.",
            repair=repair.to_dict(),
            ncu={name: parsed.to_dict() for name, parsed in ncu.items()},
        )
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Jarvis Setup Assistant acceptance checks.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    results = run_setup_checks(Path(args.root).resolve())
    failed = [item for item in results if not item.passed]
    payload = {"overall_status": "PASS" if not failed else "FAIL", "passed": len(results) - len(failed), "total": len(results), "checks": [item.to_dict() for item in results]}
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis setup acceptance: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for item in results:
            print(f"[{'PASS' if item.passed else 'FAIL'}] {item.name}: {item.message}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
