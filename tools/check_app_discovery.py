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

from jarvis.backend.app_discovery import AppDiscovery, AppEntry, AppRegistry, LaunchMethod
from jarvis.backend.app_learning import AppLearning
from jarvis.backend.orchestrator import create_runtime


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def run_app_discovery_checks(_root: Path) -> list[Check]:
    with tempfile.TemporaryDirectory(prefix="jarvis-app-discovery-") as directory:
        root = Path(directory)
        start = root / "Start"
        desktop = root / "Desktop"
        start.mkdir()
        desktop.mkdir()
        (start / "Universal App.lnk").write_bytes(b"shortcut")
        (desktop / "Desktop App.url").write_text("[InternetShortcut]", encoding="utf-8")
        executable = root / "Learned.exe"
        executable.write_bytes(b"fake")
        processes: list[dict[str, Any]] = []
        registry = AppRegistry(root / "app_registry.json", root / "app_aliases.json")
        discovery = AppDiscovery(
            registry,
            source_roots={"start_menu": [start], "desktop": [desktop], "known_locations": []},
            registry_provider=lambda: [{"name": "Registry App", "path": str(executable)}],
            uri_provider=lambda: ["spotify:", "custom:"],
            process_provider=lambda: processes,
            launcher=lambda method: processes.append({"pid": 1, "name": Path(method.path).name, "exe": method.path}),
        )
        scanned = discovery.scan()
        learning = AppLearning(registry)
        learned = learning.teach_path(str(executable), name="Learned", aliases=["mine"], user_approved=True)
        launched = discovery.launch("mine", verify_timeout=0)
        missing = discovery.launch("definitely missing", verify_timeout=0)
        runtime = create_runtime(root / "runtime")
        tools = runtime.tools.names()
        parsed = {
            command: [action.tool_name for action in runtime.ncu.parse(command).actions]
            for command in ["sprawdź aplikacje", "przeskanuj aplikacje", "naucz się tej aplikacji", "odpal Unknown App"]
        }
        return [
            Check(
                "safe_sources",
                bool(registry.find("Universal App")) and bool(registry.find("Desktop App")) and bool(registry.find("Registry App")),
                scanned,
            ),
            Check(
                "uri_and_alias_index",
                bool(registry.find("spotify")) and bool(registry.find("custom")) and registry.find("mine")[0].app_id == learned.app_id,
                {"apps": [entry.to_dict() for entry in discovery.list_apps()]},
            ),
            Check(
                "learn_and_verified_launch",
                launched["status"] == "VERIFIED" and registry.find("mine")[0].last_successful_launch_method is not None,
                launched,
            ),
            Check("not_found_teach_offer", missing["status"] == "NOT_FOUND" and "naucz" in missing["message"], missing),
            Check(
                "tools_registered",
                {"app.launch", "app.discovery.scan", "app.discovery.list", "app.discovery.details", "app.learn.active", "app.learn.path", "app.alias.add", "app.registry.remove"}.issubset(tools),
                {"tools": sorted(tools)},
            ),
            Check(
                "ncu_routes",
                parsed["sprawdź aplikacje"] == ["app.discovery.list"]
                and parsed["przeskanuj aplikacje"] == ["app.discovery.scan"]
                and parsed["naucz się tej aplikacji"] == ["app.learn.active"]
                and parsed["odpal Unknown App"] == ["app.launch"],
                parsed,
            ),
        ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check universal Windows app discovery and learning.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_app_discovery_checks(Path(args.root).resolve())
    failed = [check for check in checks if not check.passed]
    payload = {"overall_status": "PASS" if not failed else "FAIL", "passed": len(checks) - len(failed), "total": len(checks), "checks": [check.to_dict() for check in checks]}
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis app discovery: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
