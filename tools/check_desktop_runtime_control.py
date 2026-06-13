from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


def run_desktop_runtime_control_checks(root: Path) -> list[Check]:
    frontend = root / "frontend" / "aris-desktop" / "src"
    sources = {
        path.relative_to(frontend).as_posix(): _read(path)
        for path in frontend.rglob("*")
        if path.is_file() and path.suffix in {".ts", ".tsx"}
    }
    all_frontend = "\n".join(sources.values())
    agents = _read(root / "AGENTS.md")
    status_model = sources.get("lib/statusModel.ts", "")
    app_shell = sources.get("layout/AppShell.tsx", "")
    dashboard = sources.get("pages/DashboardPage.tsx", "")
    feature_page = sources.get("pages/FeaturePage.tsx", "")
    guidance = sources.get("components/BackendDownGuidance.tsx", "")
    docs = "\n".join([_read(root / "README.md"), _read(root / "docs" / "FEATURE_STATUS.md")])

    direct_spawn_markers = [
        "@tauri-apps/plugin-shell",
        "@tauri-apps/plugin-process",
        "Command.create(",
        "Command.sidecar(",
        "Child.spawn(",
    ]
    checks = [
        Check(
            "agents_latest_branch_is_master",
            "`master`" in agents
            and "latest stable project state" in agents
            and "branch from `master`" in agents
            and "aris-ui-1d-native-tauri-build" not in agents,
            {},
        ),
        Check(
            "agents_preserve_core_safety",
            all(marker in agents for marker in ["A.R.I.S. Core", "Capability Registry", "ActionBroker", "confirmed=true", "Do not present mock"]),
            {},
        ),
        Check(
            "frontend_has_no_confirmation_bypass",
            "confirmed: true" not in all_frontend,
            {},
        ),
        Check(
            "frontend_has_no_backend_process_spawn",
            not any(marker in all_frontend for marker in direct_spawn_markers),
            {"forbidden_markers": direct_spawn_markers},
        ),
        Check(
            "runtime_status_requires_evidence",
            "runtime.backend_running" in status_model
            and "runtimeStatus" in status_model
            and 'runtime.backend_running ? "RUNNING" : "STOPPED"' in status_model
            and "getRuntimeStatus" in all_frontend,
            {},
        ),
        Check(
            "native_status_requires_session_evidence",
            "nativeHostDetected ? \"OK\" : \"UNKNOWN\"" in status_model
            and "isTauri()" in app_shell
            and '{ name: "Native app", status: "OK"' not in status_model,
            {},
        ),
        Check(
            "backend_down_guidance_is_manual_and_actionable",
            all(marker in guidance for marker in ["NOT_CONNECTED", "scripts\\\\start_aris.cmd --backend", "navigator.clipboard.writeText", "Ponów połączenie", "Otwórz Setup"])
            and "Start backend" not in guidance,
            {},
        ),
        Check(
            "shipped_dashboard_has_honest_empty_state",
            all(marker in dashboard for marker in ["VITE_ARIS_SHOW_MOCK_EXECUTION", "import.meta.env.DEV", "No active A.R.I.S. task yet.", "Job System v1"])
            and "<ExecutionCard />" in dashboard,
            {},
        ),
        Check(
            "feature_pages_are_labeled_previews",
            "MOCK PREVIEW" in feature_page and 'status="MOCK_PREVIEW"' in feature_page,
            {},
        ),
        Check(
            "ui_2b_a_scope_is_documented",
            all(marker in docs for marker in ["UI-2B-A", "UI-2", "Runtime", "Job System v1"]),
            {},
        ),
    ]
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description="Check UI-2B-A desktop status honesty and de-mocked shipped dashboard.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_desktop_runtime_control_checks(Path(args.root).resolve())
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
        print(f"A.R.I.S. Desktop UI-2B-A Honesty: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
