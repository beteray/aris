from __future__ import annotations

import argparse
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import patch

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


def run_tray_runtime_checks(root: Path) -> list[Check]:
    checks = []

    # 1. Tray module imports successfully
    try:
        from jarvis.gui import tray_agent
        import os
        import psutil
        import PySide6
        tray_import_ok = True
    except Exception as exc:
        tray_import_ok = False
        tray_agent = str(exc)

    checks.append(Check("tray_module_imports", tray_import_ok, {"err": str(tray_agent) if not tray_import_ok else "OK"}))

    # 2. Tray/status helper can read runtime status without launching GUI
    try:
        status = windows_runtime.runtime_status()
        status_readable_ok = isinstance(status, dict) and "backend_running" in status and "gui_running" in status
    except Exception as exc:
        status_readable_ok = False
        status = str(exc)

    checks.append(Check("status_readable_without_gui", status_readable_ok, {"status_data": status}))

    # Set up temporary runtime for capability checking
    with tempfile.TemporaryDirectory(prefix="aris-tray-checks-") as tmp:
        runtime = create_runtime(Path(tmp))
        aris = runtime.aris_core()

        # 3. Runtime tray capabilities are registered
        required_tray_caps = {
            "runtime.tray_status",
            "runtime.open_logs",
            "runtime.open_gui",
            "runtime.open_tray",
            "runtime.diagnostics",
        }
        registered_caps = {cap.capability_id for cap in aris.capabilities.list()}
        tray_caps_registered = required_tray_caps.issubset(registered_caps)
        checks.append(Check(
            "tray_capabilities_registered",
            tray_caps_registered,
            {"missing": list(required_tray_caps - registered_caps), "registered": sorted(list(required_tray_caps & registered_caps))},
        ))

        # 4. Open logs capability is read-only/safe
        open_logs_cap = aris.capabilities.get("runtime.open_logs")
        open_logs_ok = (
            open_logs_cap is not None
            and open_logs_cap.risk == RiskLevel.READ_ONLY
        )
        checks.append(Check("open_logs_is_readonly", open_logs_ok, {"risk": str(open_logs_cap.risk) if open_logs_cap else None}))

        # 5. Open GUI / open tray capability does not fake OK if unsupported in headless test
        open_gui_res = aris.execute_capability("runtime.open_gui")
        open_tray_res = aris.execute_capability("runtime.open_tray")
        honest_open_status = (
            open_gui_res["status"] in {"PARTIAL", "NOT_CONFIGURED"}
            and open_tray_res["status"] in {"PARTIAL", "NOT_CONFIGURED"}
            and open_tray_res["details"].get("data", {}).get("tray_opened") is False
        )
        checks.append(Check(
            "open_gui_and_tray_honest_status",
            honest_open_status,
            {"open_gui": open_gui_res, "open_tray": open_tray_res},
        ))

        # 6. Autostart enable/disable remains confirmation-gated
        enable_cap = aris.capabilities.get("runtime.enable_autostart")
        disable_cap = aris.capabilities.get("runtime.disable_autostart")
        gates_ok = (
            enable_cap is not None
            and enable_cap.requires_confirmation is True
            and enable_cap.risk == RiskLevel.MEDIUM_RISK
            and disable_cap is not None
            and disable_cap.requires_confirmation is True
            and disable_cap.risk == RiskLevel.MEDIUM_RISK
        )
        checks.append(Check("autostart_gates_preserved", gates_ok, {
            "enable_risk": str(enable_cap.risk) if enable_cap else None,
            "enable_confirm": enable_cap.requires_confirmation if enable_cap else None,
            "disable_risk": str(disable_cap.risk) if disable_cap else None,
            "disable_confirm": disable_cap.requires_confirmation if disable_cap else None,
        }))

        # 7. Start/stop/restart capabilities preserve existing risk classification
        start_cap = aris.capabilities.get("runtime.start")
        stop_cap = aris.capabilities.get("runtime.stop")
        restart_cap = aris.capabilities.get("runtime.restart")
        risks_ok = (
            start_cap is not None and start_cap.risk == RiskLevel.MEDIUM_RISK
            and stop_cap is not None and stop_cap.risk == RiskLevel.MEDIUM_RISK
            and restart_cap is not None and restart_cap.risk == RiskLevel.MEDIUM_RISK
        )
        checks.append(Check("lifecycle_risks_preserved", risks_ok, {
            "start": str(start_cap.risk) if start_cap else None,
            "stop": str(stop_cap.risk) if stop_cap else None,
            "restart": str(restart_cap.risk) if restart_cap else None,
        }))

        # 8. Required natural commands route through A.R.I.S. Core without executing blocked state changes
        required_commands = {
            "otwórz tray": "runtime.open_tray",
            "pokaż status runtime": "runtime.status",
            "czy Aris działa w tle?": "runtime.status",
            "czy Aris startuje z Windowsem?": "runtime.autostart_status",
            "włącz autostart": "runtime.enable_autostart",
            "wyłącz autostart": "runtime.disable_autostart",
            "uruchom backend": "runtime.start",
            "zatrzymaj backend": "runtime.stop",
            "zrestartuj backend": "runtime.restart",
            "otwórz logi": "runtime.open_logs",
            "emergency stop": "core.stop",
        }
        with patch.object(
            windows_runtime,
            "open_logs_folder",
            return_value={"status": "OK", "message": "Safe checker stub; no external app launched."},
        ):
            command_results = {
                command: runtime.handle_user_input(command)
                for command in required_commands
            }
        commands_ok = all(
            command_results[command].get("capability_id") == capability_id
            for command, capability_id in required_commands.items()
        )
        checks.append(Check("required_natural_commands_route", commands_ok, command_results))

    # 9. Tray state-changing actions route through Core/capabilities
    tray_source = (root / "jarvis" / "gui" / "tray_agent.py").read_text(encoding="utf-8")
    direct_bypasses = [
        call
        for call in [
            "windows_runtime.start_backend(",
            "windows_runtime.stop_backend(",
            "windows_runtime.restart_backend(",
            "windows_runtime.enable_autostart(",
            "windows_runtime.disable_autostart(",
        ]
        if call in tray_source
    ]
    routing_ok = "_execute_runtime_capability" in tray_source and not direct_bypasses
    checks.append(Check("tray_state_changes_use_core", routing_ok, {"direct_bypasses": direct_bypasses}))

    # 10. Required tray menu options are present
    required_menu_labels = [
        "A.R.I.S. Status:",
        "Backend:",
        "GUI:",
        "Open A.R.I.S.",
        "Start Backend",
        "Stop Backend",
        "Restart Backend",
        "Open Logs Folder",
        "Diagnostics / Show Status",
        "Autostart:",
        "Enable Autostart",
        "Disable Autostart",
        "Emergency Stop",
        "Exit Tray",
    ]
    missing_menu_labels = [label for label in required_menu_labels if label not in tray_source]
    checks.append(Check("required_tray_menu_options_present", not missing_menu_labels, {"missing": missing_menu_labels}))

    # 11. GUI exposes cached model/runtime status and a safe logs path affordance
    gui_source = (root / "jarvis" / "gui" / "main_window.py").read_text(encoding="utf-8")
    gui_status_ok = all(
        marker in gui_source
        for marker in ["ollama_server", "autostart_enabled", "log_path", "runtime.open_logs"]
    )
    checks.append(Check("gui_runtime_status_polish", gui_status_ok, {"markers_present": gui_status_ok}))

    # 12. Phase files do not contain a committed private user path
    phase_files = [
        root / "jarvis" / "backend" / "windows_runtime.py",
        root / "jarvis" / "gui" / "tray_agent.py",
        root / "jarvis" / "gui" / "main_window.py",
        root / "jarvis" / "tools" / "windows_runtime.py",
        root / "tools" / "check_tray_runtime.py",
    ]
    private_references = [
        str(path.relative_to(root))
        for path in phase_files
        if "C:\\Users\\" in path.read_text(encoding="utf-8")
    ]
    checks.append(Check("no_private_paths_in_phase_files", not private_references, {"files": private_references}))

    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description="Check A.R.I.S. Phase 2.5B Tray Runtime UX Polish.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    checks = run_tray_runtime_checks(Path(args.root).resolve())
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
        print(f"A.R.I.S. Tray Runtime UX Polish Phase 2.5B: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
