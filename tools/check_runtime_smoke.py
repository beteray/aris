from __future__ import annotations

import argparse
import importlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus


@dataclass
class RuntimeSmokeCheck:
    name: str
    passed: bool
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "message": self.message, "details": self.details}


def _record(results: list[RuntimeSmokeCheck], name: str, passed: bool, message: str, **details: Any) -> None:
    results.append(RuntimeSmokeCheck(name, passed, message, details))


def run_runtime_smoke(root: Path) -> list[RuntimeSmokeCheck]:
    results: list[RuntimeSmokeCheck] = []
    imported = []
    import_error = ""
    for module in ["jarvis.backend.server", "jarvis.app.main"]:
        try:
            importlib.import_module(module)
            imported.append(module)
        except Exception as exc:
            import_error = f"{module}: {exc}"
            break
    _record(results, "runtime_imports", not import_error, "Backend and app main import successfully.", imported=imported, error=import_error)

    runtime = create_runtime(root)
    health = runtime.health_monitor.run_checks().to_dict()
    setup = runtime.setup_assistant.status()
    models = runtime.model_registry.get_status()
    cached_model_runtime = runtime.model_runtime.status()
    gui_runtime = runtime.runtime_activity.status()
    _record(
        results,
        "runtime_status_builds",
        bool(health.get("checks"))
        and bool(setup.get("components"))
        and isinstance(models.get("installed_models"), list)
        and bool(models.get("configured_chat_model"))
        and cached_model_runtime.get("blocks_gui") is False
        and gui_runtime.get("gui_responsiveness") == FeatureStatus.WORKING.value,
        "Health, setup status, and model configuration build from the real runtime.",
        health_summary=health.get("summary"),
        next_step=setup.get("next_step"),
        models=models,
        cached_model_runtime=cached_model_runtime,
        gui_runtime=gui_runtime,
    )

    def fail_if_llm_called(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("Heavy LLM was called by fast path.")

    original_generate = runtime.ollama.generate
    runtime.ollama.generate = fail_if_llm_called  # type: ignore[method-assign]
    try:
        greeting = runtime.handle_chat("witam")
        first_status = runtime.handle_chat("status")
        cached_status = runtime.handle_chat("status")
        stop = runtime.handle_chat("stop")
        cancel = runtime.handle_chat("anuluj")
        thanks = runtime.handle_chat("dzięki")
    finally:
        runtime.ollama.generate = original_generate  # type: ignore[method-assign]
    fast = [greeting, first_status, cached_status, stop, cancel, thanks]
    _record(
        results,
        "runtime_fast_path",
        all(item.get("fast_path") is True and item.get("llm_called") is False for item in fast)
        and greeting.get("latency_ms", 9999) < 300
        and stop.get("latency_ms", 9999) < 300
        and cached_status.get("latency_ms", 9999) < 500
        and cached_status.get("data", {}).get("cached") is True,
        "Fast path handles greetings, status cache, stop, cancel, and thanks without the heavy LLM.",
        fast_results=fast,
    )

    runtime.broker.clear_emergency_stop()
    setup_command = runtime.handle_natural_command("Jarvis, sprawdź czego brakuje")
    setup_items = setup_command.get("items", [])
    useful_setup = bool(
        setup_items
        and isinstance(setup_items[0], dict)
        and setup_items[0].get("result", {}).get("data", {}).get("next_step")
    )
    _record(
        results,
        "runtime_setup_command",
        setup_command.get("status") == "SUCCESS" and useful_setup,
        "Natural setup command returns prioritized, useful setup status.",
        result=setup_command,
    )

    checks = {item["name"]: item for item in health.get("checks", []) if isinstance(item, dict)}
    smart = checks.get("smart_home", {})
    android = runtime.android_bridge.health_check(runtime.connectors).to_dict()
    android_providers = [
        connector.health_check().to_dict()
        for connector in runtime.connectors.list_connectors()
        if connector.connector_id.startswith("android_")
    ]
    provider_working = any(item.get("status") == FeatureStatus.WORKING.value for item in android_providers)
    honest_android = android.get("status") == FeatureStatus.WORKING.value if provider_working else android.get("status") != FeatureStatus.WORKING.value
    honest_smart = smart.get("status") != FeatureStatus.WORKING.value or (
        smart.get("details", {}).get("home_assistant", {}).get("status") == "WORKING"
        and smart.get("details", {}).get("entity_count", 0) > 0
    )
    _record(
        results,
        "runtime_external_honesty",
        honest_android and honest_smart,
        "Smart Home and Android statuses do not claim WORKING without verified providers.",
        smart_home=smart,
        android=android,
        android_providers=android_providers,
    )
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run safe real-runtime Jarvis smoke checks.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    results = run_runtime_smoke(Path(args.root).resolve())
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
        print(f"Jarvis runtime smoke: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for item in results:
            print(f"[{'PASS' if item.passed else 'FAIL'}] {item.name}: {item.message}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
