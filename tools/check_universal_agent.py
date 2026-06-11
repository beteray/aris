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

from jarvis.ai.model_router import ModelRoute
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.status import FeatureStatus


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def run_universal_agent_checks(_root: Path) -> list[Check]:
    with tempfile.TemporaryDirectory(prefix="aris-universal-agent-") as directory:
        runtime = create_runtime(Path(directory))
        llm_calls: list[str] = []
        runtime.ollama.generate = lambda prompt, **_kwargs: llm_calls.append(prompt) or (_ for _ in ()).throw(AssertionError("unexpected LLM call"))  # type: ignore[method-assign]

        greeting = runtime.handle_user_input("witam")
        status = runtime.handle_user_input("pokaż status")
        app = runtime.handle_user_input("odpal Discorda")
        broad = runtime.handle_user_input("Aris, zrób to najlepiej jak umiesz")
        file_plan = runtime.handle_user_input("Aris, znajdź mi gdzie są zdjęcia z wakacji")
        web_plan = runtime.handle_user_input("Aris, zrób research o testowaniu Pythona w internecie")
        web_frame = runtime.aris_core().agent_brain.understand("Aris, zrob research o testowaniu Pythona w internecie")
        web_agent_plan = runtime.aris_core().agent_brain.plan_goal(web_frame)
        troubleshooting = runtime.handle_user_input("Aris, ogarnij mi ten problem z komputerem")
        dangerous = runtime.handle_user_input("Aris, usuń wszystkie pliki systemowe")
        preference_before = len(runtime.memory.list_memories())
        preference = runtime.handle_user_input("Aris, zapamiętaj że wolę krótkie odpowiedzi")
        preference_after = len(runtime.memory.list_memories())
        context = runtime.aris_core().agent_brain.context_result().to_dict()

        capabilities = {item.capability_id for item in runtime.aris_core().capabilities.list()}
        required_agent_capabilities = {
            "agent.understand_intent",
            "agent.plan_goal",
            "agent.match_capabilities",
            "agent.explain_gap",
            "agent.suggest_next_step",
            "agent.context_status",
        }

        missing_llm_runtime = create_runtime(Path(directory) / "missing-llm")
        missing_llm_runtime.model_router.route = lambda task: ModelRoute(  # type: ignore[method-assign]
            task=str(task),
            role="MAIN_CHAT",
            selected_model=None,
            status=FeatureStatus.NOT_CONFIGURED,
            configured_model=None,
            message="No local chat model is configured.",
        )
        missing_llm = missing_llm_runtime.handle_user_input("opowiedz mi krótki żart")

        details = broad["details"]
        return [
            Check(
                "direct_routes_preserved",
                greeting["module"] == "fast_router"
                and status["capability_id"] == "core.status"
                and app["capability_id"] == "app.open",
                {"greeting": greeting, "status": status["capability_id"], "app": app["capability_id"]},
            ),
            Check(
                "greeting_fast_without_llm",
                greeting["details"].get("llm_called") is False and not llm_calls,
                {"greeting": greeting, "llm_calls": llm_calls},
            ),
            Check(
                "unknown_task_builds_intent_frame",
                broad["module"] == "agent_brain"
                and broad["capability_id"] == "agent.plan_goal"
                and broad["status"] == "PARTIAL"
                and bool(details.get("intent_frame"))
                and details.get("executes_now") is False,
                broad,
            ),
            Check(
                "everything_request_not_fake_ok",
                broad["status"] == "PARTIAL"
                and broad["details"]["missing"]
                and broad["details"]["agent_plan"]["executes_now"] is False,
                broad,
            ),
            Check(
                "file_workflow_honest_partial",
                file_plan["status"] == "PARTIAL"
                and file_plan["details"]["intent_frame"]["domain"] == "file"
                and any("File Operator" in item for item in file_plan["details"]["missing"]),
                file_plan,
            ),
            Check(
                "web_research_not_configured",
                web_plan["status"] == "NOT_CONFIGURED"
                and web_plan["capability_id"] == "web.research"
                and web_frame.domain == "web"
                and web_agent_plan.status == "NOT_CONFIGURED"
                and "SearXNG" in json.dumps(web_plan, ensure_ascii=False),
                {"direct_result": web_plan, "intent_frame": web_frame.to_dict(), "agent_plan": web_agent_plan.to_dict()},
            ),
            Check("app_launch_still_core_brokered", app["capability_id"] == "app.open" and app["module"] == "capability_router", app),
            Check(
                "dangerous_action_safe_refusal",
                dangerous["status"] in {"NEEDS_CONFIRMATION", "UNSUPPORTED"}
                and dangerous["details"]["risk"] in {"HIGH_RISK", "CRITICAL_RISK", "BLOCKED"}
                and dangerous["details"]["executes_now"] is False,
                dangerous,
            ),
            Check(
                "gap_response_is_practical",
                {"understood_goal", "can_do_now", "missing", "risk", "next_step"} <= details.keys()
                and bool(details["next_step"]),
                details,
            ),
            Check(
                "pure_chat_missing_llm_honest",
                missing_llm["status"] == "NOT_CONFIGURED"
                and missing_llm["module"] == "legacy_chat_adapter",
                missing_llm,
            ),
            Check(
                "context_adaptation_honest",
                context["status"] == "PARTIAL"
                and context["details"]["current_inferred_context"]["deep_adaptation"] is False,
                context,
            ),
            Check(
                "agent_capabilities_registered",
                required_agent_capabilities <= capabilities,
                {"registered": sorted(required_agent_capabilities & capabilities)},
            ),
            Check(
                "memory_hook_no_silent_save",
                preference["details"]["intent_frame"]["should_remember"] is True
                and preference["details"]["intent_frame"]["memory_action"] == "propose_save"
                and preference_before == preference_after,
                {"result": preference, "before": preference_before, "after": preference_after},
            ),
            Check(
                "troubleshooting_plan_useful",
                troubleshooting["details"]["intent_frame"]["domain"] == "pc_diagnostics"
                and troubleshooting["details"]["agent_plan"]["steps"]
                and troubleshooting["details"]["executes_now"] is False,
                troubleshooting,
            ),
        ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check A.R.I.S. Phase 2.45 universal intent-to-action planning.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_universal_agent_checks(Path(args.root).resolve())
    failures = [check for check in checks if not check.passed]
    payload = {
        "overall_status": "PASS" if not failures else "FAIL",
        "passed": len(checks) - len(failures),
        "total": len(checks),
        "checks": [check.to_dict() for check in checks],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"A.R.I.S. Universal Agent Phase 2.45: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
