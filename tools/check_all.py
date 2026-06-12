from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def run(label: str, command: list[str], cwd: Path) -> int:
    print(f"\n== {label} ==")
    completed = subprocess.run(command, cwd=cwd)
    print(f"{label}: exit {completed.returncode}")
    return completed.returncode


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    python = root / ".venv" / "Scripts" / "python.exe"
    if not python.exists():
        print(f"Missing virtualenv Python: {python}")
        return 1
    print("WARNING: check_all.py is a runtime-writing check suite. It may create logs, cache, and local runtime data.")
    print("Use tools/check_all_safe.py for static read-only checks.")
    checks = [
        ("Python", [str(python), "--version"]),
        ("check_phase1", [str(python), "tools/check_phase1.py", "--skip-live-ai", "--skip-gui"]),
        ("check_phase2", [str(python), "tools/check_phase2.py"]),
        ("check_phase3", [str(python), "tools/check_phase3.py"]),
        ("check_phase4", [str(python), "tools/check_phase4.py"]),
        ("check_phase5", [str(python), "tools/check_phase5.py"]),
        ("check_phase6", [str(python), "tools/check_phase6.py"]),
        ("check_phase7", [str(python), "tools/check_phase7.py"]),
        ("check_setup", [str(python), "tools/check_setup.py"]),
        ("check_advanced_pack", [str(python), "tools/check_advanced_pack.py"]),
        ("check_smart_home", [str(python), "tools/check_smart_home.py"]),
        ("check_runtime_truthfulness", [str(python), "tools/check_runtime_truthfulness.py"]),
        ("check_app_discovery", [str(python), "tools/check_app_discovery.py"]),
        ("check_release", [str(python), "tools/check_release.py"]),
        ("check_web_search", [str(python), "tools/check_web_search.py"]),
        ("check_web_research_agent", [str(python), "tools/check_web_research_agent.py"]),
        ("check_live_web_research", [str(python), "tools/check_live_web_research.py"]),
        ("check_searxng_setup", [str(python), "tools/check_searxng_setup.py"]),
        ("check_runtime_smoke", [str(python), "tools/check_runtime_smoke.py"]),
        ("audit_project", [str(python), "tools/audit_project.py"]),
        ("pip check", [str(python), "-m", "pip", "check"]),
        ("pytest", [str(python), "-m", "pytest"]),
        ("compileall", [str(python), "-m", "compileall", "jarvis", "tests", "tools"]),
        ("check_ollama", [str(python), "tools/check_ollama.py"]),
        ("check_model_roles", [str(python), "tools/check_model_roles.py"]),
        ("check_vision_model", [str(python), "tools/check_vision_model.py"]),
        ("update_checklist_status", [str(python), "tools/update_checklist_status.py"]),
    ]
    failures = [label for label, command in checks if run(label, command, root) != 0]
    if failures:
        print("\nFailed checks:")
        for label in failures:
            print(f"- {label}")
        return 1
    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
