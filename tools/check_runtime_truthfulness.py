from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.ai.natural_command_understanding import NcuAction, ParsedCommand
from jarvis.backend.action_types import ToolExecution
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.permissions import PermissionMode, RiskLevel
from jarvis.backend.status import FeatureStatus
from jarvis.backend.tool_registry import ToolSpec
from jarvis.internet.page_reader import validate_public_url


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def run_runtime_truthfulness_checks(_root: Path) -> list[Check]:
    with tempfile.TemporaryDirectory(prefix="aris-truthfulness-") as directory:
        root = Path(directory)
        plugin_dir = root / "jarvis" / "plugins" / "manifest_only"
        plugin_dir.mkdir(parents=True)
        (plugin_dir / "plugin.json").write_text(
            json.dumps({"name": "manifest_only", "enabled": True, "tools": ["system.status"]}),
            encoding="utf-8",
        )
        runtime = create_runtime(root)
        runtime.set_mode("CONTROL")
        executions: list[str] = []
        runtime.tools.register(
            ToolSpec(
                name="truth.pending",
                description="Truthfulness confirmation test.",
                risk=RiskLevel.MEDIUM_RISK,
                required_mode=PermissionMode.CONTROL,
                handler=lambda _args, _context: executions.append("ran") or ToolExecution.success("ran"),
            )
        )
        parsed = ParsedCommand(
            original_text="truth pending",
            language="en",
            confidence=1.0,
            goal="test",
            actions=[
                NcuAction(
                    intent="test",
                    target=None,
                    risk=RiskLevel.MEDIUM_RISK.value,
                    requires_confirmation=True,
                    required_confirmation="voice",
                    tool_name="truth.pending",
                )
            ],
        )
        pending = runtime.action_queue.run_parsed_command(parsed)
        pending_id = str(pending["pending_confirmation"]["id"])
        rejected = runtime.confirm_pending_action(False, "voice", pending_id)

        with patch("jarvis.tools.web_tools.webbrowser.open", side_effect=AssertionError("silent browser open")):
            web = runtime.broker.execute("web.search", args={"query": "truthfulness"})
        android = runtime.broker.execute("android.send_text", args={"message": "truthfulness"})
        before_retry = len(runtime.android_bridge.load_queue())
        retry = runtime.broker.execute("android.retry_queue", confirmed=True, confirmation_kind="voice")
        after_retry = len(runtime.android_bridge.load_queue())
        health = {check.name: check for check in runtime.health_monitor.run_checks().checks}
        plugins = runtime.plugins.health_checks(runtime.tools)
        try:
            validate_public_url("http://127.0.0.1")
            unsafe_blocked = False
        except ValueError:
            unsafe_blocked = True

        return [
            Check("confirmed_false_rejects", rejected["status"] == "CANCELLED" and executions == [], rejected),
            Check(
                "voice_missing_honest",
                health["voice_input"].status == FeatureStatus.NOT_CONFIGURED
                and health["voice_output"].status == FeatureStatus.NOT_CONFIGURED,
                {"input": health["voice_input"].to_dict(), "output": health["voice_output"].to_dict()},
            ),
            Check(
                "android_not_delivered",
                android.data.get("delivery_status") == "NOT_CONFIGURED"
                and before_retry == after_retry
                and "DELIVERED" not in json.dumps(retry.data),
                {"send": android.to_dict(), "retry": retry.to_dict()},
            ),
            Check(
                "plan_only_partial",
                health["mode_planner"].status == FeatureStatus.PARTIAL
                and health["routines"].status == FeatureStatus.PARTIAL,
                {"mode": health["mode_planner"].to_dict(), "routines": health["routines"].to_dict()},
            ),
            Check(
                "manifest_only_plugins_partial",
                bool(plugins) and all(item.status != FeatureStatus.WORKING for item in plugins),
                {"checks": [item.to_dict() for item in plugins]},
            ),
            Check(
                "web_search_no_silent_ui",
                web.data.get("browser_opened") is False and web.data.get("suggested_tool") == "browser.open_search",
                web.to_dict(),
            ),
            Check("unsafe_url_blocked", unsafe_blocked, {"url": "http://127.0.0.1"}),
        ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check structured no-fake-success runtime behavior.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_runtime_truthfulness_checks(Path(args.root).resolve())
    failed = [check for check in checks if not check.passed]
    payload = {
        "overall_status": "PASS" if not failed else "FAIL",
        "passed": len(checks) - len(failed),
        "total": len(checks),
        "checks": [check.to_dict() for check in checks],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"A.R.I.S. runtime truthfulness: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
