from __future__ import annotations

import ast
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    required = [
        root / "jarvis" / "backend" / "server.py",
        root / "jarvis" / "backend" / "api_security.py",
        root / "jarvis" / "core" / "aris_core.py",
        root / "jarvis" / "core" / "capability_registry.py",
        root / "jarvis" / "core" / "result.py",
        root / "jarvis" / "core" / "daily_ux.py",
        root / "jarvis" / "core" / "intent_frame.py",
        root / "jarvis" / "core" / "agent_brain.py",
        root / "tools" / "check_daily_ux.py",
        root / "tools" / "check_universal_agent.py",
        root / "tools" / "check_universal_task_engine.py",
        root / "tools" / "check_no_fake_execution.py",
        root / "tools" / "check_task_state_machine.py",
        root / "tools" / "check_tool_builder.py",
        root / "tools" / "check_windows_runtime.py",
        root / "tools" / "check_tray_runtime.py",
        root / "jarvis" / "backend" / "windows_runtime.py",
        root / "jarvis" / "tools" / "windows_runtime.py",
        root / "jarvis" / "backend" / "runtime_activity.py",
        root / "jarvis" / "gui" / "chat_worker.py",
        root / "tools" / "check_responsiveness.py",
        root / "jarvis" / "internet" / "page_reader.py",
        root / "jarvis" / "internet" / "research_agent.py",
        root / "jarvis" / "internet" / "source_ranker.py",
        root / "jarvis" / "tools" / "web_tools.py",
        root / "jarvis" / "tools" / "web_research.py",
        root / "tools" / "check_web_research_agent.py",
        root / "tools" / "check_live_web_research.py",
        root / "tools" / "check_searxng_setup.py",
        root / "tests" / "test_searxng_provider.py",
        root / "tests" / "test_searxng_setup_flow.py",
        root / "docs" / "SEARXNG_SETUP.md",
        root / "scripts" / "check_searxng.cmd",
        root / "scripts" / "setup_searxng_env.cmd",
        root / "tools" / "check_premium_frontend.py",
        root / "tools" / "check_desktop_onboarding.py",
        root / "tools" / "check_desktop_runtime_control.py",
        root / "tools" / "check_frontend_backend_bridge.py",
        root / "tools" / "check_job_system.py",
        root / "docs" / "TASK_STATE_MACHINE.md",
        root / "jarvis" / "core" / "task_state.py",
        root / "jarvis" / "core" / "task_orchestrator.py",
        root / "jarvis" / "core" / "jobs.py",
        root / "jarvis" / "core" / "job_store.py",
        root / "tools" / "check_tauri_native_readiness.py",
        root / "frontend" / "aris-desktop" / "package.json",
        root / "frontend" / "aris-desktop" / "src" / "App.tsx",
        root / "frontend" / "aris-desktop" / "README.md",
        root / "scripts" / "check_tauri_native.cmd",
        root / "data" / "app_registry.example.json",
        root / "data" / "app_aliases.example.json",
    ]
    failures: list[str] = []
    for path in required:
        if not path.exists():
            failures.append(f"missing: {path.relative_to(root)}")
            continue
        if path.suffix == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            except SyntaxError as exc:
                failures.append(f"syntax: {path.relative_to(root)}: {exc}")
    gitignore = (root / ".gitignore").read_text(encoding="utf-8")
    for local_path in ["data/app_registry.json", "data/app_aliases.json"]:
        if local_path not in gitignore:
            failures.append(f"not ignored: {local_path}")
    print("A.R.I.S. static read-only checks:", "PASS" if not failures else "FAIL")
    for failure in failures:
        print(f"- {failure}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
