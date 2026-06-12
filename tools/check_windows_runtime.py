from __future__ import annotations

import argparse
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.orchestrator import create_runtime
from jarvis.core.result import CoreStatus
from jarvis.backend.permissions import RiskLevel
from jarvis.backend import windows_runtime


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def run_windows_runtime_checks(root: Path) -> list[Check]:
    checks = []

    # 1. Scripts Exist
    scripts_dir = root / "scripts"
    required_scripts = [
        "start_aris.cmd",
        "stop_aris.cmd",
        "restart_aris.cmd",
        "status_aris.cmd",
    ]
    scripts_ok = True
    script_details = {}
    for script in required_scripts:
        path = scripts_dir / script
        exists = path.exists()
        script_details[script] = {"exists": exists, "path": str(path)}
        if not exists:
            scripts_ok = False
            
    checks.append(Check("scripts_exist", scripts_ok, script_details))

    # 2. Scripts use venv and resolve relative path safely (no private paths)
    venv_ok = True
    no_private_ok = True
    script_content_details = {}
    for script in required_scripts:
        path = scripts_dir / script
        if path.exists():
            content = path.read_text(encoding="utf-8", errors="ignore")
            uses_venv = ".venv\\Scripts\\python.exe" in content
            no_private = "C:\\Users\\" not in content and "/Users/" not in content
            script_content_details[script] = {
                "uses_venv": uses_venv,
                "no_private_paths": no_private,
                "length": len(content),
            }
            if not uses_venv:
                venv_ok = False
            if not no_private:
                no_private_ok = False
        else:
            venv_ok = False
            no_private_ok = False

    checks.append(Check("scripts_use_venv", venv_ok, script_content_details))
    checks.append(Check("no_private_references_in_scripts", no_private_ok, script_content_details))

    # 3. Dry-run plans
    try:
        enable_plan = windows_runtime.enable_autostart_dry_run()
        disable_plan = windows_runtime.disable_autostart_dry_run()
        dry_run_ok = isinstance(enable_plan, list) and isinstance(disable_plan, list) and len(enable_plan) > 0
    except Exception as exc:
        dry_run_ok = False
        enable_plan = []
        disable_plan = str(exc)

    checks.append(Check("dry_run_autostart_plans", dry_run_ok, {"enable_plan": enable_plan, "disable_plan": disable_plan}))

    # Set up temporary runtime for capability checking
    with tempfile.TemporaryDirectory(prefix="aris-runtime-checks-") as tmp:
        runtime = create_runtime(Path(tmp))
        aris = runtime.aris_core()

        # 4. Capabilities Registered
        required_caps = {
            "runtime.status",
            "runtime.start",
            "runtime.stop",
            "runtime.restart",
            "runtime.logs",
            "runtime.autostart_status",
            "runtime.enable_autostart",
            "runtime.disable_autostart",
            "runtime.package_status",
        }
        registered_caps = {cap.capability_id for cap in aris.capabilities.list()}
        caps_registered = required_caps.issubset(registered_caps)
        checks.append(Check(
            "runtime_capabilities_registered",
            caps_registered,
            {"missing": list(required_caps - registered_caps), "registered": sorted(list(required_caps & registered_caps))},
        ))

        # 5. runtime.status works and returns valid structure
        status_res = aris.execute_capability("runtime.status")
        status_details = status_res.get("details", {})
        if "data" in status_details:
            status_details = status_details["data"]
        status_ok = (
            status_res["status"] == "OK"
            and "backend_running" in status_details
            and "gui_running" in status_details
            and "autostart_enabled" in status_details
        )
        checks.append(Check("runtime_status_works", status_ok, status_res))

        # 6. runtime.autostart_status works and is read-only
        autostart_cap = aris.capabilities.get("runtime.autostart_status")
        autostart_ok = (
            autostart_cap is not None
            and autostart_cap.risk == RiskLevel.READ_ONLY
        )
        checks.append(Check("autostart_status_is_readonly", autostart_ok, {"risk": str(autostart_cap.risk) if autostart_cap else None}))

        # 7. runtime.enable_autostart requires confirmation (has MEDIUM_RISK or requires confirmation)
        enable_cap = aris.capabilities.get("runtime.enable_autostart")
        enable_confirmed_required = (
            enable_cap is not None
            and enable_cap.requires_confirmation is True
            and enable_cap.risk == RiskLevel.MEDIUM_RISK
        )
        checks.append(Check("autostart_enable_requires_confirmation", enable_confirmed_required, {
            "risk": str(enable_cap.risk) if enable_cap else None,
            "requires_confirmation": enable_cap.requires_confirmation if enable_cap else None
        }))

        # 8. runtime.package_status does not fake OK (returns PARTIAL)
        pkg_res = aris.execute_capability("runtime.package_status")
        pkg_details = pkg_res.get("details", {})
        if "data" in pkg_details:
            pkg_details = pkg_details["data"]
        pkg_ok = (
            pkg_res["status"] == "PARTIAL"
            and "details" in pkg_details
            and "exe_ready" in pkg_details["details"]
            and pkg_details["details"]["exe_ready"] is False
        )
        checks.append(Check("package_status_does_not_fake_ok", pkg_ok, pkg_res))

    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description="Check A.R.I.S. Phase 2.5A Windows Runtime Foundation.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    checks = run_windows_runtime_checks(Path(args.root).resolve())
    failures = [check for check in checks if not check.passed]
    
    import json
    payload = {
        "overall_status": "PASS" if not failures else "FAIL",
        "passed": len(checks) - len(failures),
        "total": len(checks),
        "checks": [check.to_dict() for check in checks],
    }
    
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"A.R.I.S. Windows Runtime Foundation Phase 2.5A: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
            
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
