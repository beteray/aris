from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.orchestrator import create_runtime
from jarvis.connectors.app_connector_base import ApplicationConnector


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def run_runtime_truthfulness_checks(_root: Path) -> list[Check]:
    with tempfile.TemporaryDirectory(prefix="jarvis-truthfulness-") as directory:
        runtime = create_runtime(Path(directory))

        def fail(*_args: object, **_kwargs: object) -> object:
            raise AssertionError("Freeform LLM was called.")

        runtime.ollama.generate = fail  # type: ignore[method-assign]
        smart = runtime.handle_chat("zgaś światło")
        setup = runtime.handle_chat("sprawdź czego brakuje")
        repair = runtime.handle_chat("napraw siebie")
        status = runtime.handle_chat("status")
        guarded = runtime.handle_chat("sprawdź kompletnie nieznany moduł")

        runtime.set_mode("ASSIST")
        discord = runtime.connectors.get("discord")
        spotify = runtime.connectors.get("spotify")
        if isinstance(discord, ApplicationConnector):
            discord.launch = lambda extra_args=None: {"verified": True, "verification_note": "process detected"}  # type: ignore[method-assign]
        if isinstance(spotify, ApplicationConnector):
            spotify.launch = lambda extra_args=None: {"verified": False, "verification_note": "not detected"}  # type: ignore[method-assign]
        apps = runtime.handle_chat("odpal Discorda i Spotify")

        return [
            Check("smart_home_no_fake_success", "Zgaszone" not in smart["message"] and smart["llm_called"] is False, smart),
            Check(
                "setup_real_status",
                setup["items"][0]["result"]["tool_name"] == "setup.status"
                and "Windows Update" not in setup["message"]
                and "driver" not in setup["message"].lower(),
                setup,
            ),
            Check(
                "self_repair_routing",
                repair["items"][0]["result"]["tool_name"] == "self_repair.plan"
                and repair["items"][0]["result"]["verification"]["will_execute"] is False,
                repair,
            ),
            Check(
                "app_launch_truthfulness",
                len(apps.get("items", [])) == 2
                and "Otworzyłem Discord" in apps["message"]
                and "nie mogę potwierdzić wyniku" in apps["message"],
                apps,
            ),
            Check(
                "useful_status",
                all(label in status["message"] for label in ["Ollama:", "Modele:", "Głos:", "Android:", "Smart Home:", "Web:"]),
                status,
            ),
            Check(
                "action_guard",
                guarded["status"] == "NO_ACTION" and guarded["llm_called"] is False and guarded["data"]["fake_success_guard"] is True,
                guarded,
            ),
            Check(
                "model_runtime_nonblocking",
                runtime.model_runtime.status()["state"] == "COLD" and runtime.model_runtime.status()["blocks_fast_path"] is False,
                runtime.model_runtime.status(),
            ),
        ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check deterministic routing and no-fake-success runtime behavior.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_runtime_truthfulness_checks(Path(args.root).resolve())
    failed = [check for check in checks if not check.passed]
    payload = {
        "overall_status": "PASS" if not failed else "FAIL",
        "passed": len(checks) - len(failed),
        "total": len(checks),
        "checks": [check.to_dict() for check in checks],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis runtime truthfulness: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
