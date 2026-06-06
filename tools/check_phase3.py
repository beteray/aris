from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus
from tools.check_phase1 import run_phase1_checks
from tools.check_phase2 import run_phase2_checks


PHASE3_TOOLS = {
    "android.status",
    "android.send_text",
    "android.syncthing_send_text",
    "android.send_file",
    "android.queue",
    "android.retry_queue",
    "android.adb_status",
    "android.kdeconnect_ping",
    "android.kdeconnect_share",
    "android.scrcpy_launch",
    "android.localsend_launch",
}

PHASE3_CONNECTORS = {
    "android_ntfy",
    "android_syncthing",
    "android_kde_connect",
    "android_adb",
    "android_scrcpy",
    "android_localsend",
}

HONEST_ANDROID_STATUSES = {
    FeatureStatus.WORKING.value,
    FeatureStatus.PARTIAL.value,
    FeatureStatus.NOT_CONFIGURED.value,
    FeatureStatus.ERROR.value,
}


@dataclass
class Phase3Check:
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


def _record(results: list[Phase3Check], name: str, passed: bool, message: str, **details: Any) -> None:
    results.append(Phase3Check(name=name, passed=passed, message=message, details=details))


def _write_config(root: Path, config: dict[str, object]) -> None:
    data_dir = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "config.json").write_text(json.dumps(config), encoding="utf-8")


def _new_runtime_root() -> tempfile.TemporaryDirectory[str]:
    return tempfile.TemporaryDirectory(prefix="jarvis_phase3_")


def _check_previous_phases(root: Path, results: list[Phase3Check], include_previous: bool) -> None:
    if not include_previous:
        _record(results, "phase3_previous_phase_regression", True, "Previous phase regression checks skipped by flag.")
        return
    phase1_failures = [item.to_dict() for item in run_phase1_checks(root, live_ai=False, gui=False) if not item.passed]
    phase2_failures = [item.to_dict() for item in run_phase2_checks(root) if not item.passed]
    failures = {"phase1": phase1_failures, "phase2": phase2_failures}
    _record(
        results,
        "phase3_previous_phase_regression",
        not phase1_failures and not phase2_failures,
        "Phase 1 and Phase 2 still pass."
        if not phase1_failures and not phase2_failures
        else "Previous phase regression check failed.",
        failures=failures,
    )


def _check_registry_and_status(results: list[Phase3Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        missing_tools = sorted(PHASE3_TOOLS - runtime.tools.names())
        missing_connectors = sorted(
            connector_id for connector_id in PHASE3_CONNECTORS if runtime.connectors.get(connector_id) is None
        )
        _record(
            results,
            "phase3_registry",
            not missing_tools and not missing_connectors,
            "Phase 3 Android tools and connectors are registered."
            if not missing_tools and not missing_connectors
            else "Some Android tools/connectors are missing.",
            missing_tools=missing_tools,
            missing_connectors=missing_connectors,
        )

        status = runtime.broker.execute("android.status")
        aggregate = runtime.android_bridge.health_check(runtime.connectors)
        checks = status.data.get("checks", []) if isinstance(status.data, dict) else []
        statuses = {check.get("name"): check.get("status") for check in checks if isinstance(check, dict)}
        working_count = sum(1 for value in statuses.values() if value == FeatureStatus.WORKING.value)
        aggregate_honest = (
            aggregate.status == FeatureStatus.WORKING
            if working_count
            else aggregate.status in {
                FeatureStatus.NOT_CONFIGURED,
                FeatureStatus.PARTIAL,
                FeatureStatus.ERROR,
            }
        )
        _record(
            results,
            "phase3_honest_status",
            status.status == ActionStatus.SUCCESS
            and PHASE3_CONNECTORS.issubset(statuses)
            and all(value in HONEST_ANDROID_STATUSES for value in statuses.values())
            and aggregate_honest,
            "Android bridge status reports honest states for every bridge.",
            result=status.to_dict(),
            aggregate=aggregate.to_dict(),
        )


def _check_no_fake_delivery_and_queue(results: list[Phase3Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        runtime.set_mode("ASSIST")
        result = runtime.broker.execute(
            "android.send_text",
            args={"title": "Jarvis", "message": "Queue me until Android is configured"},
        )
        queue = runtime.broker.execute("android.queue")
        _record(
            results,
            "phase3_no_fake_delivery_queue",
            result.status == ActionStatus.NOT_CONFIGURED
            and result.data.get("delivery_status") == "NOT_CONFIGURED"
            and bool(result.data.get("queued_id"))
            and queue.status == ActionStatus.SUCCESS
            and queue.data.get("pending_count") == 1,
            "Unconfigured Android delivery does not fake send; it records a retryable queue item.",
            send_result=result.to_dict(),
            queue=queue.to_dict(),
        )


def _check_syncthing_and_retry(results: list[Phase3Check]) -> None:
    with _new_runtime_root() as tmp:
        root = Path(tmp)
        runtime = create_runtime(root)
        runtime.set_mode("ASSIST")
        first = runtime.broker.execute("android.send_text", args={"title": "Jarvis", "message": "Retry later"})
        shared = root / "phone_sync"
        shared.mkdir()
        _write_config(root, {"android": {"syncthing": {"shared_folder": str(shared)}}})
        runtime = create_runtime(root)
        runtime.set_mode("CONTROL")
        retry = runtime.broker.execute(
            "android.retry_queue",
            confirmed=True,
            confirmation_kind="voice",
        )
        queue = runtime.broker.execute("android.queue")
        delivered = list((shared / "Jarvis_Android_Inbox").glob("*.txt"))
        _record(
            results,
            "phase3_retry_queue",
            first.status == ActionStatus.NOT_CONFIGURED
            and retry.status == ActionStatus.SUCCESS
            and queue.data.get("pending_count") == 0
            and len(delivered) == 1
            and "Retry later" in delivered[0].read_text(encoding="utf-8"),
            "Queued Android text can be retried through Syncthing when it becomes configured.",
            first=first.to_dict(),
            retry=retry.to_dict(),
            queue=queue.to_dict(),
            delivered=[str(path) for path in delivered],
        )

    with _new_runtime_root() as tmp:
        root = Path(tmp)
        shared = root / "phone_sync"
        shared.mkdir()
        _write_config(root, {"android": {"syncthing": {"shared_folder": str(shared)}}})
        runtime = create_runtime(root)
        runtime.set_mode("ASSIST")
        sent = runtime.broker.execute(
            "android.send_text",
            args={"title": "Jarvis", "message": "Hello Android"},
        )
        delivered = Path(str(sent.data.get("path", "")))
        _record(
            results,
            "phase3_syncthing_text_delivery",
            sent.status == ActionStatus.SUCCESS
            and sent.data.get("provider") == "syncthing"
            and sent.data.get("delivery_status") == "QUEUED"
            and delivered.exists(),
            "Syncthing text delivery writes a real file into the configured shared folder.",
            result=sent.to_dict(),
        )


def _check_sensitive_and_ncu(results: list[Phase3Check]) -> None:
    with _new_runtime_root() as tmp:
        root = Path(tmp)
        shared = root / "phone_sync"
        shared.mkdir()
        _write_config(root, {"android": {"syncthing": {"shared_folder": str(shared)}}})
        runtime = create_runtime(root)
        runtime.set_mode("ASSIST")
        secret = runtime.broker.execute(
            "android.send_text",
            args={"title": "Jarvis", "message": "api_key=abc123"},
        )
        runtime.context_stack.set("active_browser_url", "https://example.com/news", source="phase3_check")
        link = runtime.ncu.parse("wyslij ten link na Androida")
        runtime.context_stack.set("last_search_result", "https://example.com/source", source="phase3_check")
        sources = runtime.ncu.parse("wyslij zrodla na telefon")
        phone = runtime.ncu.parse("sprawdz telefon")
        screen = runtime.ncu.parse("pokaz ekran telefonu")
        _record(
            results,
            "phase3_sensitive_and_ncu",
            secret.status == ActionStatus.NEEDS_CONFIRMATION
            and link.actions[0].tool_name == "android.send_text"
            and link.actions[0].args["message"] == "https://example.com/news"
            and sources.actions[0].tool_name == "android.send_text"
            and sources.actions[0].args["message"] == "https://example.com/source"
            and phone.actions[0].tool_name == "android.status"
            and screen.actions[0].tool_name == "android.scrcpy_launch"
            and screen.actions[0].requires_confirmation,
            "Sensitive Android sends require confirmation and Phase 3 NCU commands route to broker tools.",
            secret=secret.to_dict(),
            link=link.to_dict(),
            sources=sources.to_dict(),
            phone=phone.to_dict(),
            screen=screen.to_dict(),
        )


def run_phase3_checks(root: Path, include_previous: bool = True) -> list[Phase3Check]:
    results: list[Phase3Check] = []
    _check_previous_phases(root, results, include_previous=include_previous)
    _check_registry_and_status(results)
    _check_no_fake_delivery_and_queue(results)
    _check_syncthing_and_retry(results)
    _check_sensitive_and_ncu(results)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Jarvis Phase 3 Android acceptance checks.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of a text table.")
    parser.add_argument("--skip-previous", action="store_true", help="Skip Phase 1/2 regression checks.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    results = run_phase3_checks(root, include_previous=not args.skip_previous)
    failed = [item for item in results if not item.passed]
    payload = {
        "phase": "Phase 3",
        "overall_status": "PASS" if not failed else "FAIL",
        "passed": len(results) - len(failed),
        "total": len(results),
        "checks": [item.to_dict() for item in results],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis Phase 3 acceptance: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for item in results:
            marker = "PASS" if item.passed else "FAIL"
            print(f"[{marker}] {item.name}: {item.message}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
