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

from jarvis.backend import server
from jarvis.backend.orchestrator import create_runtime


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def run_daily_ux_checks(_root: Path) -> list[Check]:
    with tempfile.TemporaryDirectory(prefix="aris-daily-ux-") as directory:
        root = Path(directory)
        runtime = create_runtime(root)
        status = runtime.handle_user_input("pokaż status")
        diagnostics = runtime.handle_user_input("sprawdź co nie działa")
        capabilities = runtime.handle_user_input("co możesz zrobić?")
        repair = runtime.handle_user_input("napraw co możesz")
        jobs = runtime.handle_user_input("pokaż zadania")
        current = runtime.handle_user_input("co teraz robisz?")
        onboarding = runtime.handle_user_input("jak zacząć?")
        missing = runtime.handle_user_input("co jest nieskonfigurowane?")
        prefixed = runtime.handle_user_input("Aris, pokaż status.")
        unsupported = runtime.aris_core().execute_capability("app.close")

        runtime.set_mode("CONTROL")
        server._runtime = runtime
        try:
            api_risky = server.core_execute_capability(
                "android.send_file",
                server.CoreCapabilityRequest(
                    args={"source": str(root / "missing.txt")},
                    confirmed=True,
                    confirmation_kind="voice",
                ),
            )
        finally:
            server._runtime = None

        status_groups = status["details"].get("groups", {})
        diagnostics_keys = {
            "critical_problems",
            "partial_features",
            "not_configured",
            "safe_repairs_available",
            "requires_user_decision",
            "do_not_touch_yet",
        }
        component_statuses = {item["id"]: item["status"] for item in status["details"]["components"]}
        component_details = {item["id"]: item.get("details") or {} for item in status["details"]["components"]}
        registry_statuses = {
            capability_id: runtime.aris_core().capabilities.get(capability_id).status.value
            for capability_id in ["web.search", "android.status", "voice.status", "llm.status"]
        }
        return [
            Check("daily_status_structured", status["capability_id"] == "core.status" and {"OK", "PARTIAL", "NOT_CONFIGURED", "FAILED"} <= status_groups.keys(), status),
            Check("identity_prefix_routes", prefixed["capability_id"] == "core.status", prefixed),
            Check("daily_diagnostics_grouped", diagnostics["capability_id"] == "health.check" and diagnostics_keys <= diagnostics["details"].keys(), diagnostics),
            Check(
                "capability_help_practical",
                capabilities["capability_id"] == "core.help"
                and "PARTIAL:" in capabilities["message"]
                and all(
                    item.get("command_examples")
                    for group in capabilities["details"]["groups"].values()
                    for item in group
                ),
                capabilities,
            ),
            Check("safe_repair_only", repair["capability_id"] == "repair.safe_fix" and repair["details"]["installed_packages"] is False and repair["details"]["modified_config"] is False and repair["details"]["deleted_user_files"] is False, repair),
            Check("jobs_honest_empty_state", jobs["status"] == "PARTIAL" and jobs["details"]["background_job_system"] == "NOT_CONFIGURED" and jobs["details"]["fake_background_execution"] is False, jobs),
            Check("current_activity_safe", current["status"] == "PARTIAL" and current["capability_id"] == "daily.current_activity", current),
            Check("onboarding_help", onboarding["capability_id"] == "daily.onboarding" and onboarding["details"]["configuration"]["remote_access"] == "NOT_READY", onboarding),
            Check("not_configured_filter", missing["details"]["status_filter"] == "NOT_CONFIGURED" and set(missing["details"]["groups"]) == {"NOT_CONFIGURED"}, missing),
            Check(
                "integration_statuses_match_registry",
                component_statuses["web_search"] == registry_statuses["web.search"]
                and component_statuses["android"] == registry_statuses["android.status"]
                and component_statuses["voice"] == registry_statuses["voice.status"]
                and component_statuses["llm"] == registry_statuses["llm.status"],
                {"components": component_statuses, "registry": registry_statuses},
            ),
            Check(
                "responsiveness_diagnostics_visible",
                "ollama_runtime" in component_statuses
                and component_statuses.get("gui_responsiveness") == "OK"
                and component_details.get("ollama_runtime", {}).get("blocks_gui") is False
                and component_details.get("gui_responsiveness", {}).get("active_request_state") == "idle",
                {"components": component_statuses, "details": component_details},
            ),
            Check("unsupported_not_ok", unsupported["status"] == "UNSUPPORTED", unsupported),
            Check("api_execute_no_confirmation_bypass", api_risky["status"] == "NEEDS_CONFIRMATION", api_risky),
        ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check A.R.I.S. Phase 2 daily UX and diagnostics.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_daily_ux_checks(Path(args.root).resolve())
    failures = [check for check in checks if not check.passed]
    payload = {
        "overall_status": "PASS" if not failures else "FAIL",
        "passed": len(checks) - len(failures),
        "total": len(checks),
        "checks": [check.to_dict() for check in checks],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"A.R.I.S. Daily UX Phase 2: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
