from __future__ import annotations

import argparse
import json
import subprocess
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


def run_premium_frontend_checks(root: Path) -> list[Check]:
    frontend = root / "frontend" / "aris-desktop"
    required = [
        "package.json", "tailwind.config.ts", "README.md", "src/App.tsx", "src/layout/AppShell.tsx",
        "src/components/Sidebar.tsx", "src/components/TopBar.tsx", "src/components/ExecutionCard.tsx",
        "src/components/CommandInput.tsx", "src/components/ui/ConfirmationModal.tsx",
        "src/motion/easing.ts", "src/motion/transitions.ts", "src/motion/variants.ts",
        "src/mocks/dashboard.ts", "src/mocks/status.ts", "src/mocks/tasks.ts", "src/lib/arisApi.ts",
        "src/lib/backendBridge.ts", "src/lib/setupStorage.ts", "src/lib/statusModel.ts",
        "src/components/OnboardingWizard.tsx", "src/pages/SettingsPage.tsx", "src/pages/StatusPage.tsx",
        "src/components/CoreResultPanel.tsx", "src/components/PendingActionModal.tsx", "src/pages/CapabilitiesPage.tsx",
        "src/components/JobFeed.tsx", "src/pages/TasksPage.tsx",
        "src-tauri/tauri.conf.json", "src-tauri/Cargo.toml",
    ]
    missing = [item for item in required if not (frontend / item).exists()]
    generated_dirs = {"node_modules", "dist", ".vite", "target"}
    all_text = "\n".join(
        path.read_text(encoding="utf-8", errors="replace")
        for path in frontend.rglob("*")
        if path.is_file()
        and path.suffix in {".ts", ".tsx", ".css", ".json", ".md"}
        and not generated_dirs.intersection(path.parts)
    ) if frontend.exists() else ""
    package = json.loads((frontend / "package.json").read_text(encoding="utf-8")) if (frontend / "package.json").exists() else {}
    artifact_paths = [
        "frontend/aris-desktop/node_modules",
        "frontend/aris-desktop/dist",
        "frontend/aris-desktop/.vite",
        "frontend/aris-desktop/src-tauri/target",
    ]
    gitignore = (root / ".gitignore").read_text(encoding="utf-8", errors="replace") if (root / ".gitignore").exists() else ""

    def git_output(*args: str) -> list[str]:
        result = subprocess.run(
            ["git", *args],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        return [line.strip() for line in result.stdout.splitlines() if line.strip()] if result.returncode == 0 else []

    tracked_artifacts = git_output("ls-files", "--", *artifact_paths)
    changed_python_backend = [path for path in git_output("diff", "--name-only", "HEAD", "--", "jarvis") if path.startswith("jarvis/")]
    allowed_backend_changes = {
        "jarvis/backend/server.py",
        "jarvis/backend/orchestrator.py",
        "jarvis/core/jobs.py",
        "jarvis/core/job_store.py",
        "jarvis/core/aris_core.py",
        "jarvis/core/capability_matcher.py",
        "jarvis/core/__init__.py",
        "jarvis/core/task_engine.py",
        "jarvis/core/task_orchestrator.py",
        "jarvis/core/task_planner.py",
        "jarvis/core/task_state.py",
        "jarvis/core/universal_task.py",
    }
    unexpected_backend_changes = [path for path in changed_python_backend if path not in allowed_backend_changes]
    checks = [
        Check("frontend_structure", frontend.exists() and not missing, {"missing": missing}),
        Check("modern_stack", all(item in package.get("dependencies", {}) for item in ["react", "framer-motion", "@tauri-apps/api"]), {"dependencies": package.get("dependencies", {})}),
        Check("motion_system", all(marker in all_text for marker in ["AnimatePresence", "prefers-reduced-motion", "layoutId"]), {}),
        Check("mock_data_explicit", all(marker in all_text for marker in ["MOCK_ACTIVE_TASK", "MOCK PREVIEW", "VITE_ARIS_SHOW_MOCK_EXECUTION"]), {}),
        Check("real_job_feed", all(marker in all_text for marker in ["LIVE TASK FEED", "getJobs", "selected.cancellable", "Backend disconnected - no live task data."]), {}),
        Check("safe_backend_bridge", all(marker in all_text for marker in ["/core/input", "confirmed: false", "NOT_CONNECTED", "WRONG_URL"]) and "confirmed: true" not in all_text, {}),
        Check("onboarding_and_setup_storage", "OnboardingWizard" in all_text and "aris_desktop_setup_v1" in all_text and "localStorage" in all_text, {}),
        Check("backend_unavailable_state", "Backend not connected" in all_text and "scripts\\start_aris.cmd --backend" in all_text, {}),
        Check("safety_truthfulness", "confirmed: false" in all_text and "Frontend nie omija reguł Core ani brokera." in all_text, {}),
        Check("no_proprietary_branding", not any(marker in all_text for marker in ["ChatGPT", "Claude", "Apple logo"]), {}),
        Check("build_artifacts_ignored", all(path + "/" in gitignore for path in artifact_paths), {"paths": artifact_paths}),
        Check("build_artifacts_not_tracked", not tracked_artifacts, {"tracked": tracked_artifacts}),
        Check("native_requirements_documented", all(marker in all_text for marker in ["Rust and Cargo", "MSVC", "Windows 10 or 11 SDK"]), {}),
        Check("python_backend_scope_limited", (root / "jarvis" / "backend" / "server.py").exists() and not unexpected_backend_changes, {"changed": changed_python_backend, "unexpected": unexpected_backend_changes}),
    ]
    return checks


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_premium_frontend_checks(Path(args.root).resolve())
    failures = [item for item in checks if not item.passed]
    payload = {"overall_status": "PASS" if not failures else "FAIL", "passed": len(checks) - len(failures), "total": len(checks), "checks": [item.to_dict() for item in checks]}
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"A.R.I.S. Premium Tauri Frontend: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
