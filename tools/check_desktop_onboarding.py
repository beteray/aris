from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient

from jarvis.backend.server import app


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def run_desktop_onboarding_checks(root: Path) -> list[Check]:
    frontend = root / "frontend" / "aris-desktop"
    required = [
        "src/components/OnboardingWizard.tsx",
        "src/pages/SettingsPage.tsx",
        "src/pages/StatusPage.tsx",
        "src/lib/backendBridge.ts",
        "src/lib/arisApi.ts",
        "src/lib/setupStorage.ts",
        "src/lib/statusModel.ts",
    ]
    missing = [path for path in required if not (frontend / path).exists()]
    sources = {
        path.relative_to(frontend).as_posix(): path.read_text(encoding="utf-8", errors="replace")
        for path in (frontend / "src").rglob("*")
        if path.is_file() and path.suffix in {".ts", ".tsx"}
    }
    all_text = "\n".join(sources.values())
    bridge = sources.get("src/lib/arisApi.ts", "")
    onboarding = sources.get("src/components/OnboardingWizard.tsx", "")
    settings = sources.get("src/pages/SettingsPage.tsx", "")
    storage = sources.get("src/lib/setupStorage.ts", "")
    server = (root / "jarvis" / "backend" / "server.py").read_text(encoding="utf-8", errors="replace")

    button_issues: list[str] = []
    for path, text in sources.items():
        for tag in re.findall(r"<button\b[^>]*>", text, flags=re.DOTALL):
            if not any(marker in tag for marker in ["onClick=", "disabled", "type="]):
                button_issues.append(f"{path}: {tag[:100]}")

    client = TestClient(app, client=("127.0.0.1", 50000))
    allowed = client.options(
        "/health",
        headers={"Origin": "http://127.0.0.1:1420", "Access-Control-Request-Method": "GET"},
    )
    denied = client.options(
        "/health",
        headers={"Origin": "https://example.com", "Access-Control-Request-Method": "GET"},
    )

    return [
        Check("desktop_onboarding_structure", not missing, {"missing": missing}),
        Check(
            "first_run_has_seven_steps",
            all(marker in onboarding for marker in ["Witaj w A.R.I.S.", "Podstawowe ustawienia", "Bezpieczeństwo", "Połączenie z backendem", "Modele lokalne", "Badania internetowe", "Gotowe"]),
            {},
        ),
        Check("setup_storage_local_nonsensitive", "aris_desktop_setup_v1" in storage and "localStorage" in storage and "token" not in storage.lower(), {}),
        Check(
            "bridge_loopback_only",
            all(marker in bridge for marker in ["127.0.0.1", "localhost", "::1", "WRONG_URL"]) and "loopback" in bridge,
            {},
        ),
        Check(
            "bridge_routes_through_core",
            all(marker in bridge for marker in ["/health", "/setup/status", "/core/capabilities", "/core/input"]) and "confirmed: false" in bridge and "confirmed: true" not in bridge,
            {},
        ),
        Check(
            "backend_unavailable_state",
            "NOT_CONNECTED" in all_text and "Backend not connected" in all_text and "scripts\\start_aris.cmd --backend" in all_text,
            {},
        ),
        Check(
            "settings_controls_exist",
            all(marker in settings for marker in ["Resetuj konfigurację", "Testuj połączenie", "Zapisz ustawienia", "SESSION EVIDENCE"]),
            {},
        ),
        Check("no_statically_dead_buttons", not button_issues, {"issues": button_issues}),
        Check(
            "no_direct_system_execution",
            not any(marker in all_text for marker in ["@tauri-apps/plugin-shell", "Command.create(", "confirmed: true"]),
            {},
        ),
        Check(
            "local_cors_is_restricted",
            "CORSMiddleware" in server
            and 'allow_origins=["*"]' not in server
            and allowed.headers.get("access-control-allow-origin") == "http://127.0.0.1:1420"
            and denied.headers.get("access-control-allow-origin") is None,
            {
                "allowed_origin": allowed.headers.get("access-control-allow-origin"),
                "denied_origin": denied.headers.get("access-control-allow-origin"),
            },
        ),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check UI-2A onboarding, real state, and safe backend bridge.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_desktop_onboarding_checks(Path(args.root).resolve())
    failures = [check for check in checks if not check.passed]
    payload = {
        "overall_status": "PASS" if not failures else "FAIL",
        "passed": len(checks) - len(failures),
        "total": len(checks),
        "checks": [check.to_dict() for check in checks],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=True))
    else:
        print(f"A.R.I.S. Desktop Onboarding UI-2A: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
