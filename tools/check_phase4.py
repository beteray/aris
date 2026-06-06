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
from tools.check_phase3 import run_phase3_checks


PHASE4_CONNECTORS = {
    "windows",
    "browser",
    "android",
    "file_explorer",
    "media",
    "spotify",
    "discord",
    "obs",
    "vscode",
    "game_launcher",
    "windows_settings",
}

PHASE4_TOOLS = {
    "app_connector.list",
    "app_connector.status",
    "app_connector.launch",
    "app_connector.search",
    "app_connector.capabilities",
    "vscode.open_path",
    "connector_builder.create",
    "connector_builder.list",
    "connector_builder.inspect_process",
    "connector_builder.teach_macro",
}

HONEST_CONNECTOR_STATUSES = {
    FeatureStatus.WORKING.value,
    FeatureStatus.PARTIAL.value,
    FeatureStatus.NOT_CONFIGURED.value,
    FeatureStatus.COMING_SOON.value,
    FeatureStatus.DISABLED.value,
    FeatureStatus.ERROR.value,
    FeatureStatus.UNSUPPORTED.value,
}

REQUIRED_METADATA_KEYS = {
    "app_id",
    "connector_id",
    "display_name",
    "aliases",
    "category",
    "capabilities",
    "auth_required",
    "risk_levels",
    "confirmation",
    "verification",
    "fallbacks",
    "limitations",
}


@dataclass
class Phase4Check:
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


def _record(results: list[Phase4Check], name: str, passed: bool, message: str, **details: Any) -> None:
    results.append(Phase4Check(name=name, passed=passed, message=message, details=details))


def _new_runtime_root() -> tempfile.TemporaryDirectory[str]:
    return tempfile.TemporaryDirectory(prefix="jarvis_phase4_")


def _write_config(root: Path, config: dict[str, object]) -> None:
    data_dir = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "config.json").write_text(json.dumps(config), encoding="utf-8")


def _check_previous_phases(root: Path, results: list[Phase4Check], include_previous: bool) -> None:
    if not include_previous:
        _record(results, "phase4_previous_phase_regression", True, "Previous phase regression checks skipped by flag.")
        return
    phase1_failures = [item.to_dict() for item in run_phase1_checks(root, live_ai=False, gui=False) if not item.passed]
    phase2_failures = [item.to_dict() for item in run_phase2_checks(root) if not item.passed]
    phase3_failures = [item.to_dict() for item in run_phase3_checks(root, include_previous=False) if not item.passed]
    failures = {"phase1": phase1_failures, "phase2": phase2_failures, "phase3": phase3_failures}
    _record(
        results,
        "phase4_previous_phase_regression",
        not phase1_failures and not phase2_failures and not phase3_failures,
        "Phase 1, Phase 2, and Phase 3 still pass."
        if not phase1_failures and not phase2_failures and not phase3_failures
        else "Previous phase regression check failed.",
        failures=failures,
    )


def _check_registry_and_metadata(results: list[Phase4Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        missing_tools = sorted(PHASE4_TOOLS - runtime.tools.names())
        missing_connectors = sorted(
            connector_id for connector_id in PHASE4_CONNECTORS if runtime.connectors.get(connector_id) is None
        )
        bad_metadata: dict[str, list[str]] = {}
        bad_statuses: dict[str, str] = {}
        for connector_id in sorted(PHASE4_CONNECTORS):
            connector = runtime.connectors.get(connector_id)
            if connector is None:
                continue
            metadata = connector.metadata()
            missing_keys = sorted(REQUIRED_METADATA_KEYS - metadata.keys())
            if missing_keys or not metadata.get("capabilities"):
                bad_metadata[connector_id] = missing_keys or ["capabilities"]
            status = connector.health_check().status.value
            if status not in HONEST_CONNECTOR_STATUSES:
                bad_statuses[connector_id] = status
        _record(
            results,
            "phase4_registry_and_metadata",
            not missing_tools and not missing_connectors and not bad_metadata and not bad_statuses,
            "Phase 4 connectors and tools are registered with generic metadata."
            if not missing_tools and not missing_connectors and not bad_metadata and not bad_statuses
            else "Some Phase 4 tools/connectors/metadata are missing.",
            missing_tools=missing_tools,
            missing_connectors=missing_connectors,
            bad_metadata=bad_metadata,
            bad_statuses=bad_statuses,
        )


def _check_connector_tools(results: list[Phase4Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        listed = runtime.broker.execute("app_connector.list")
        capabilities = runtime.broker.execute("app_connector.capabilities")
        status = runtime.broker.execute("app_connector.status", args={"connector_id": "windows_settings"})
        listed_ids = {
            item.get("connector_id")
            for item in listed.data.get("connectors", [])
            if isinstance(item, dict)
        }
        capability_ids = {
            item.get("connector_id")
            for item in capabilities.data.get("connectors", [])
            if isinstance(item, dict)
        }
        metadata = status.data.get("metadata", {}) if isinstance(status.data, dict) else {}
        _record(
            results,
            "phase4_connector_tools",
            listed.status == ActionStatus.SUCCESS
            and capabilities.status == ActionStatus.SUCCESS
            and status.status == ActionStatus.SUCCESS
            and PHASE4_CONNECTORS.issubset(listed_ids)
            and PHASE4_CONNECTORS.issubset(capability_ids)
            and REQUIRED_METADATA_KEYS.issubset(metadata.keys())
            and status.data["health"]["status"] == FeatureStatus.PARTIAL.value,
            "Connector list/status/capabilities tools report real connector metadata.",
            listed=listed.to_dict(),
            capabilities=capabilities.to_dict(),
            status=status.to_dict(),
        )


def _check_spotify_search_honesty(results: list[Phase4Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        blocked = runtime.broker.execute(
            "app_connector.search",
            args={"connector_id": "spotify", "query": "Kanye West"},
        )
        runtime.set_mode("ASSIST")
        search = runtime.broker.execute(
            "app_connector.search",
            args={"connector_id": "spotify", "query": "Kanye West"},
        )
        _record(
            results,
            "phase4_spotify_search_honesty",
            blocked.status == ActionStatus.BLOCKED
            and search.status == ActionStatus.SUCCESS
            and search.data.get("capability_status") == FeatureStatus.PARTIAL.value
            and search.data.get("playback_started") is False
            and "open.spotify.com/search" in str(search.data.get("search_url", "")),
            "Spotify search prepares a real fallback and does not claim playback.",
            blocked=blocked.to_dict(),
            search=search.to_dict(),
        )


def _check_launch_gating_and_not_configured(results: list[Phase4Check]) -> None:
    with _new_runtime_root() as tmp:
        root = Path(tmp)
        _write_config(
            root,
            {
                "application_connectors": {
                    "discord": {
                        "executable": sys.executable,
                        "process_names": [Path(sys.executable).name],
                        "fallback_commands": [],
                    },
                    "game_launcher": {
                        "executable": "",
                        "process_names": [],
                        "fallback_commands": [],
                    },
                }
            },
        )
        runtime = create_runtime(root)
        blocked = runtime.broker.execute(
            "app_connector.launch",
            args={"connector_id": "discord", "extra_args": ["-c", "import time; time.sleep(1)"]},
        )
        runtime.set_mode("ASSIST")
        launched = runtime.broker.execute(
            "app_connector.launch",
            args={"connector_id": "discord", "extra_args": ["-c", "import time; time.sleep(1)"]},
        )
        missing = runtime.broker.execute("app_connector.launch", args={"connector_id": "game_launcher"})
        _record(
            results,
            "phase4_launch_gating_and_not_configured",
            blocked.status == ActionStatus.BLOCKED
            and launched.status == ActionStatus.SUCCESS
            and launched.data.get("connector_id") == "discord"
            and missing.status == ActionStatus.NOT_CONFIGURED,
            "Connector launches are broker-gated and missing launch targets report NOT_CONFIGURED.",
            blocked=blocked.to_dict(),
            launched=launched.to_dict(),
            missing=missing.to_dict(),
        )


def _check_partial_connector_limitations_and_ncu(results: list[Phase4Check]) -> None:
    with _new_runtime_root() as tmp:
        runtime = create_runtime(Path(tmp))
        statuses = {
            connector_id: runtime.broker.execute("app_connector.status", args={"connector_id": connector_id}).to_dict()
            for connector_id in ["discord", "obs", "vscode", "game_launcher", "windows_settings"]
        }
        missing_limitations = [
            connector_id
            for connector_id, payload in statuses.items()
            if not payload.get("data", {}).get("metadata", {}).get("limitations")
        ]
        parsed = runtime.ncu.parse("odpal Spotify i wlacz cos z Kanye West")
        tool_names = [action.tool_name for action in parsed.actions]
        _record(
            results,
            "phase4_partial_limitations_and_ncu",
            not missing_limitations
            and all(
                payload["status"] == ActionStatus.SUCCESS.value
                and payload["data"]["health"]["status"] in HONEST_CONNECTOR_STATUSES
                for payload in statuses.values()
            )
            and tool_names == ["app_connector.launch", "app_connector.search"]
            and parsed.actions[1].args == {"connector_id": "spotify", "query": "Kanye West"},
            "Partial/deeper-control connectors disclose limitations, and NCU routes Phase 4 app commands to broker tools.",
            statuses=statuses,
            parsed=parsed.to_dict(),
            missing_limitations=missing_limitations,
        )


def run_phase4_checks(root: Path, include_previous: bool = True) -> list[Phase4Check]:
    results: list[Phase4Check] = []
    _check_previous_phases(root, results, include_previous=include_previous)
    _check_registry_and_metadata(results)
    _check_connector_tools(results)
    _check_spotify_search_honesty(results)
    _check_launch_gating_and_not_configured(results)
    _check_partial_connector_limitations_and_ncu(results)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Jarvis Phase 4 connector acceptance checks.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of a text table.")
    parser.add_argument("--skip-previous", action="store_true", help="Skip Phase 1/2/3 regression checks.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    results = run_phase4_checks(root, include_previous=not args.skip_previous)
    failed = [item for item in results if not item.passed]
    payload = {
        "phase": "Phase 4",
        "overall_status": "PASS" if not failed else "FAIL",
        "passed": len(results) - len(failed),
        "total": len(results),
        "checks": [item.to_dict() for item in results],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Jarvis Phase 4 acceptance: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for item in results:
            marker = "PASS" if item.passed else "FAIL"
            print(f"[{marker}] {item.name}: {item.message}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
