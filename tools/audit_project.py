from __future__ import annotations

import argparse
import ast
import importlib
import inspect
import json
import pkgutil
import sys
import tempfile
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import jarvis
from jarvis.backend.action_types import ActionStatus
from jarvis.backend.config import DEFAULT_CONFIG
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.safety import SensitivityLevel, detect_sensitive_content
from jarvis.backend.status import FeatureStatus


VALID_STATUSES = {status.value for status in FeatureStatus}
ALLOWED_DUPLICATE_MODULES = {
    "__init__.py",
    "aliases.py",
    "android_bridge.py",
    "file_manager.py",
    "macros.py",
    "windows_runtime.py",  # backend manager plus broker-facing tool adapter
}


@dataclass
class AuditCheck:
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


def _record(results: list[AuditCheck], name: str, passed: bool, message: str, **details: Any) -> None:
    results.append(AuditCheck(name=name, passed=passed, message=message, details=details))


def _check_structure(root: Path, results: list[AuditCheck]) -> None:
    required = [
        "jarvis/backend",
        "jarvis/tools",
        "jarvis/connectors",
        "jarvis/android",
        "jarvis/gui",
        "tests",
        "tools",
        "README.md",
        "pyproject.toml",
    ]
    missing = [item for item in required if not (root / item).exists()]
    inconsistent = [str(path.relative_to(root)) for path in root.glob("jarvis/**/jarvis")]
    _record(
        results,
        "audit_structure",
        not missing and not inconsistent,
        "Project structure is organized and has no nested conflicting jarvis package."
        if not missing and not inconsistent
        else "Project structure has missing or conflicting paths.",
        missing=missing,
        inconsistent_paths=inconsistent,
    )


def _check_imports(results: list[AuditCheck]) -> None:
    failures: dict[str, str] = {}
    modules = [item.name for item in pkgutil.walk_packages(jarvis.__path__, prefix="jarvis.")]
    for module_name in sorted(modules):
        try:
            importlib.import_module(module_name)
        except Exception as exc:
            failures[module_name] = str(exc)
    _record(
        results,
        "audit_imports",
        not failures,
        "All A.R.I.S. compatibility modules import successfully." if not failures else "Some A.R.I.S. compatibility modules have broken imports.",
        failures=failures,
        imported_count=len(modules) - len(failures),
    )


def _check_duplicates_and_dead_candidates(root: Path, results: list[AuditCheck]) -> None:
    by_name: dict[str, list[str]] = defaultdict(list)
    for path in (root / "jarvis").rglob("*.py"):
        by_name[path.name].append(str(path.relative_to(root)))
    unexpected = {
        name: paths
        for name, paths in by_name.items()
        if len(paths) > 1 and name not in ALLOWED_DUPLICATE_MODULES
    }

    imported_modules: set[str] = set()
    for path in [*(root / "jarvis").rglob("*.py"), *(root / "tests").rglob("*.py"), *(root / "tools").rglob("*.py")]:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_modules.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.add(node.module)
    candidates: list[str] = []
    entrypoint_exempt = {
        "jarvis.app.main",
        "jarvis.backend.server",
        "jarvis.backend.orchestrator",
    }
    for path in (root / "jarvis").rglob("*.py"):
        if path.name == "__init__.py":
            continue
        module = ".".join(path.relative_to(root).with_suffix("").parts)
        if module in entrypoint_exempt:
            continue
        if not any(name == module or name.startswith(module + ".") for name in imported_modules):
            candidates.append(str(path.relative_to(root)))
    _record(
        results,
        "audit_duplicates_dead_candidates",
        not unexpected,
        "No unexpected duplicate module names; dead/unused candidates were reported for review."
        if not unexpected
        else "Unexpected duplicate module names detected.",
        unexpected_duplicates=unexpected,
        dead_or_unused_candidates=sorted(candidates),
        note="Candidates are informational because dynamic/plugin imports can make static analysis incomplete.",
    )


def _check_health_honesty(root: Path, results: list[AuditCheck]) -> None:
    runtime = create_runtime(root)
    checks = [check.to_dict() for check in runtime.health_monitor.run_checks().checks]
    invalid = [check for check in checks if check["status"] not in VALID_STATUSES]
    suspicious = [
        check
        for check in checks
        if check["status"] == FeatureStatus.WORKING.value
        and any(marker in check["message"].lower() for marker in ["not configured", "not implemented", "coming soon", "0/"])
    ]
    aggregate = next((check for check in checks if check["name"] == "android_bridge"), None)
    aggregate_bad = bool(
        aggregate
        and aggregate["status"] == FeatureStatus.WORKING.value
        and aggregate.get("details", {}).get("working_count") == 0
    )
    _record(
        results,
        "audit_health_honesty",
        not invalid and not suspicious and not aggregate_bad,
        "Health statuses use the approved vocabulary and no obvious fake WORKING state was detected."
        if not invalid and not suspicious and not aggregate_bad
        else "Health status honesty issues detected.",
        invalid=invalid,
        suspicious_working=suspicious,
        android_aggregate_bad=aggregate_bad,
    )


def _check_exposed_placeholders(results: list[AuditCheck]) -> None:
    with tempfile.TemporaryDirectory(prefix="jarvis_audit_tools_") as tmp:
        runtime = create_runtime(Path(tmp))
        placeholder_handlers: list[str] = []
        for spec in runtime.tools.list_tools():
            try:
                source = inspect.getsource(spec.handler)
            except (OSError, TypeError):
                continue
            if "raise NotImplementedError" in source or source.strip().endswith("pass"):
                placeholder_handlers.append(spec.name)
        _record(
            results,
            "audit_exposed_placeholders",
            not placeholder_handlers,
            "No registered tool handler is an exposed placeholder."
            if not placeholder_handlers
            else "Registered placeholder tool handlers detected.",
            placeholder_handlers=placeholder_handlers,
        )


def _check_config_and_secrets(root: Path, results: list[AuditCheck]) -> None:
    unsafe_default = DEFAULT_CONFIG.get("default_mode") != "SAFE"
    sensitive_paths: list[str] = []
    paths = [root / ".env.example", *(root / "data").glob("*.json")]
    for path in paths:
        if not path.exists():
            continue
        finding = detect_sensitive_content(path.read_text(encoding="utf-8", errors="ignore"))
        if finding.level == SensitivityLevel.SEVERE_SECRET:
            sensitive_paths.append(str(path.relative_to(root)))
    _record(
        results,
        "audit_config_and_plaintext_secrets",
        not unsafe_default and not sensitive_paths,
        "Default mode is SAFE and no severe secret-looking plaintext was detected in config/state files."
        if not unsafe_default and not sensitive_paths
        else "Unsafe default config or plaintext secret-looking state detected.",
        unsafe_default_mode=unsafe_default,
        sensitive_paths=sensitive_paths,
    )


def _check_broker_logging(results: list[AuditCheck]) -> None:
    with tempfile.TemporaryDirectory(prefix="jarvis_audit_broker_") as tmp:
        root = Path(tmp)
        runtime = create_runtime(root)
        runtime.set_mode("ASSIST")
        result = runtime.broker.execute("notes.create", args={"title": "Audit", "content": "broker log proof"})
        log_path = root / "logs" / "actions.jsonl"
        text = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
        _record(
            results,
            "audit_broker_logging",
            result.status == ActionStatus.SUCCESS and "notes.create" in text and "action_result" in text,
            "A real state-changing action executed through Action Broker and wrote an action log."
            if result.status == ActionStatus.SUCCESS and "notes.create" in text and "action_result" in text
            else "Broker/action logging verification failed.",
            result=result.to_dict(),
            log_path=str(log_path),
        )


def _check_api_broker_safety(root: Path, results: list[AuditCheck]) -> None:
    source = (root / "jarvis" / "backend" / "server.py").read_text(encoding="utf-8")
    fake_confirmation = "confirmed=True" in source
    required_broker_routes = ['"android.send_text"', '"android.scrcpy_launch"', "tool_name=tool_name", ".broker.execute("]
    missing_broker_routes = [pattern for pattern in required_broker_routes if pattern not in source]
    _record(
        results,
        "audit_api_broker_safety",
        not fake_confirmation and not missing_broker_routes,
        "Risky/generic API action routes use Action Broker and do not fake confirmation."
        if not fake_confirmation and not missing_broker_routes
        else "API broker/confirmation safety issue detected.",
        fake_confirmation=fake_confirmation,
        missing_broker_routes=missing_broker_routes,
    )


def _check_task_state_machine(root: Path, results: list[AuditCheck]) -> None:
    required = [
        root / "docs" / "TASK_STATE_MACHINE.md",
        root / "jarvis" / "core" / "task_state.py",
        root / "jarvis" / "core" / "task_orchestrator.py",
        root / "tools" / "check_task_state_machine.py",
    ]
    missing = [str(path.relative_to(root)) for path in required if not path.exists()]
    orchestrator_source = (
        (root / "jarvis" / "core" / "task_orchestrator.py").read_text(encoding="utf-8")
        if not missing
        else ""
    )
    unsafe_confirmation = "confirmed=True" in orchestrator_source or "confirmed = True" in orchestrator_source
    missing_paths = [
        marker
        for marker in ["_registry.get", "_broker.execute"]
        if marker not in orchestrator_source
    ]
    _record(
        results,
        "audit_task_state_machine",
        not missing and not unsafe_confirmation and not missing_paths,
        "CORE-5A state machine files exist and require registry/broker paths without inline confirmation."
        if not missing and not unsafe_confirmation and not missing_paths
        else "CORE-5A state machine wiring or safety markers are missing.",
        missing=missing,
        unsafe_confirmation=unsafe_confirmation,
        missing_paths=missing_paths,
    )


def _check_readme(root: Path, results: list[AuditCheck]) -> None:
    readme = (root / "README.md").read_text(encoding="utf-8", errors="ignore")
    required = [
        "check_phase1.py",
        "check_phase7.py",
        "check_setup.py",
        "check_advanced_pack.py",
        "check_desktop_onboarding.py",
        "check_desktop_runtime_control.py",
        "check_tauri_native_readiness.py",
        "check_frontend_backend_bridge.py",
        "check_job_system.py",
        "check_universal_task_engine.py",
        "check_no_fake_execution.py",
        "check_task_state_machine.py",
        "check_tool_builder.py",
        "audit_project.py",
    ]
    missing = [item for item in required if item not in readme]
    _record(
        results,
        "audit_readme_instructions",
        not missing,
        "README contains all required checker instructions." if not missing else "README is missing checker instructions.",
        missing=missing,
    )


def run_project_audit(root: Path) -> list[AuditCheck]:
    results: list[AuditCheck] = []
    _check_structure(root, results)
    _check_imports(results)
    _check_duplicates_and_dead_candidates(root, results)
    _check_health_honesty(root, results)
    _check_exposed_placeholders(results)
    _check_config_and_secrets(root, results)
    _check_broker_logging(results)
    _check_api_broker_safety(root, results)
    _check_task_state_machine(root, results)
    _check_readme(root, results)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit A.R.I.S. project structure, health honesty, safety, and runtime behavior.")
    parser.add_argument("--root", default=".", help="Project root.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args()
    results = run_project_audit(Path(args.root).resolve())
    failed = [item for item in results if not item.passed]
    payload = {
        "overall_status": "PASS" if not failed else "FAIL",
        "passed": len(results) - len(failed),
        "total": len(results),
        "checks": [item.to_dict() for item in results],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"A.R.I.S. project audit: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for item in results:
            print(f"[{'PASS' if item.passed else 'FAIL'}] {item.name}: {item.message}")
            candidates = item.details.get("dead_or_unused_candidates")
            if candidates:
                print(f"  Informational dead/unused candidates: {', '.join(candidates)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
