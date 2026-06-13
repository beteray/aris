from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient

from jarvis.backend.server import app
from tools.check_premium_frontend import run_premium_frontend_checks


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


def _git_lines(root: Path, *args: str) -> list[str]:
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


def run_frontend_backend_bridge_checks(root: Path) -> list[Check]:
    frontend = root / "frontend" / "aris-desktop"
    src = frontend / "src"
    required = [
        src / "lib" / "arisApi.ts",
        src / "components" / "CoreResultPanel.tsx",
        src / "components" / "PendingActionModal.tsx",
        src / "pages" / "CapabilitiesPage.tsx",
        src / "components" / "JobFeed.tsx",
        src / "pages" / "TasksPage.tsx",
    ]
    missing = [str(path.relative_to(root)) for path in required if not path.exists()]
    sources = {
        path.relative_to(src).as_posix(): _read(path)
        for path in src.rglob("*")
        if path.is_file() and path.suffix in {".ts", ".tsx"}
    }
    all_frontend = "\n".join(sources.values())
    api = sources.get("lib/arisApi.ts", "")
    shell = sources.get("layout/AppShell.tsx", "")
    pending = sources.get("components/PendingActionModal.tsx", "")
    capabilities = sources.get("pages/CapabilitiesPage.tsx", "")
    server = _read(root / "jarvis" / "backend" / "server.py")
    raw_fetch_files = sorted(path for path, text in sources.items() if "fetch(" in text)
    direct_execution_markers = [
        "@tauri-apps/plugin-shell",
        "@tauri-apps/plugin-process",
        "Command.create(",
        "Command.sidecar(",
        "/actions/",
        "/files/",
        "/android/",
        "/emergency-stop",
    ]
    direct_execution_found = [marker for marker in direct_execution_markers if marker in all_frontend]
    client = TestClient(app, client=("127.0.0.1", 50000))
    allowed = client.options(
        "/core/input",
        headers={"Origin": "http://127.0.0.1:1420", "Access-Control-Request-Method": "POST"},
    )
    denied = client.options(
        "/core/input",
        headers={"Origin": "https://example.com", "Access-Control-Request-Method": "POST"},
    )
    artifact_paths = [
        "frontend/aris-desktop/node_modules",
        "frontend/aris-desktop/dist",
        "frontend/aris-desktop/.vite",
        "frontend/aris-desktop/src-tauri/target",
    ]
    tracked_artifacts = _git_lines(root, "ls-files", "--", *artifact_paths)
    premium_failures = [check.name for check in run_premium_frontend_checks(root) if not check.passed]

    return [
        Check("bridge_structure", not missing, {"missing": missing}),
        Check(
            "typed_api_contract",
            all(marker in api for marker in [
                "getBackendHealth", "getCapabilities", "sendCoreInput", "executeCapability",
                "approvePendingAction", "rejectPendingAction", "getRuntimeStatus",
                "getJobs", "getJob", "cancelJob",
            ]) and "VITE_ARIS_BACKEND_URL" in all_frontend,
            {},
        ),
        Check(
            "bounded_loopback_requests",
            all(marker in api for marker in ["AbortSignal.timeout", "127.0.0.1", "localhost", "::1", "WRONG_URL"]),
            {},
        ),
        Check(
            "components_use_core_only",
            raw_fetch_files == ["lib/arisApi.ts"] and not direct_execution_found,
            {"raw_fetch_files": raw_fetch_files, "forbidden_markers_found": direct_execution_found},
        ),
        Check(
            "capability_execute_cannot_inline_confirm",
            "confirmed: false" in api and "confirmed: true" not in all_frontend and "confirmed=False" in server,
            {},
        ),
        Check(
            "pending_id_confirmation_flow",
            all(marker in api for marker in ["/commands/confirm", "pending_action_id", "Boolean(pendingId)"])
            and all(marker in shell for marker in ["extractPendingAction", "approvePendingAction", "rejectPendingAction"])
            and all(marker in pending for marker in ["action.id", "CONFIRM", "required_confirmation", 'useEffect(() => setTyped(""), [action?.id])']),
            {},
        ),
        Check(
            "real_capabilities_with_labeled_fallback",
            all(marker in capabilities for marker in ["capability.capability_id", "capability.risk", "MOCK PREVIEW", "Backend disconnected - mock mode"]),
            {},
        ),
        Check(
            "restricted_local_cors",
            'allow_origins=["*"]' not in server
            and allowed.headers.get("access-control-allow-origin") == "http://127.0.0.1:1420"
            and denied.headers.get("access-control-allow-origin") is None,
            {
                "allowed_origin": allowed.headers.get("access-control-allow-origin"),
                "denied_origin": denied.headers.get("access-control-allow-origin"),
            },
        ),
        Check("premium_frontend_regression", not premium_failures, {"failures": premium_failures}),
        Check("build_artifacts_not_tracked", not tracked_artifacts, {"tracked": tracked_artifacts}),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the broker-safe A.R.I.S. premium frontend backend bridge.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_frontend_backend_bridge_checks(Path(args.root).resolve())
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
        print(f"A.R.I.S. Frontend Backend Bridge UI-2: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
