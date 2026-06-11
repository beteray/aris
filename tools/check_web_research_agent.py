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

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.backend.permissions import RiskLevel
from jarvis.internet.page_reader import PageReadResult, validate_public_url
from jarvis.internet.research_agent import detect_freshness_required
from jarvis.internet.source_ranker import QUALITY_LABELS, classify_source_quality
from jarvis.internet.web_search import SearchResult


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def run_web_research_checks(root: Path) -> list[Check]:
    checks: list[Check] = []
    with tempfile.TemporaryDirectory(prefix="aris-web-research-") as tmp:
        runtime = create_runtime(Path(tmp))
        required = {
            "web.research",
            "web.search",
            "web.read_page",
            "web.rank_sources",
            "web.freshness_check",
            "web.provider_status",
            "web.searxng_status",
            "web.live_smoke_test",
            "web.setup_instructions",
            "web.open_search_fallback",
        }
        capabilities = {item.capability_id for item in runtime.aris_core().capabilities.list()}
        checks.append(Check("research_capabilities_registered", required <= capabilities, {"missing": sorted(required - capabilities)}))

        with patch("jarvis.tools.web_tools.webbrowser.open", side_effect=AssertionError("research opened browser")):
            missing = runtime.broker.execute("web.research", args={"query": "local first assistants"})
        checks.append(Check(
            "missing_provider_honest",
            missing.status == ActionStatus.NOT_CONFIGURED
            and missing.data.get("sources") == []
            and missing.data.get("citations") == []
            and missing.data.get("missing_configuration") == ["SearXNG"],
            missing.to_dict(),
        ))

        fallback = runtime.tools.get("web.open_search_fallback")
        checks.append(Check(
            "browser_fallback_separate",
            fallback is not None and fallback.risk == RiskLevel.LOW_RISK and missing.tool_name == "web.research",
            {"fallback": fallback.to_dict() if fallback else None},
        ))

        parsed = {
            command: runtime.ncu.parse(command).to_dict()
            for command in [
                "zrób research o Pythonie",
                "znajdź mi Python w internecie",
                "sprawdź świeże informacje o Pythonie",
                "porównaj źródła o Pythonie",
                "przeczytaj i streść tę stronę: https://example.com",
            ]
        }
        routing_ok = all(item["actions"] and item["actions"][0]["tool_name"] in {"web.research", "web.read_page"} for item in parsed.values())
        checks.append(Check("natural_research_commands_route", routing_ok, parsed))

        frame = runtime.aris_core().agent_brain.understand("znajdź mi najnowsze informacje o Pythonie")
        checks.append(Check("agent_brain_maps_web_domain", frame.domain == "web" and frame.requires_web, frame.to_dict()))

        clarification_results = {
            command: runtime.handle_user_input(command)
            for command in ["czy to jest aktualne?", "znajdź rozwiązanie tego błędu"]
        }
        clarification_ok = all(
            result.get("status") == "PARTIAL"
            and result.get("module") == "agent_brain"
            and "Podaj temat researchu lub pytanie." in result.get("details", {}).get("missing", [])
            for result in clarification_results.values()
        )
        checks.append(Check("missing_topic_requests_clarification", clarification_ok, clarification_results))

        unsafe = runtime.broker.execute("web.read_page", args={"url": "http://127.0.0.1/private"})
        checks.append(Check("unsafe_url_blocked", unsafe.status == ActionStatus.ERROR and unsafe.data.get("page_read") is False, unsafe.to_dict()))

        freshness = runtime.broker.execute("web.freshness_check", args={"query": "najnowsze informacje dzisiaj"})
        checks.append(Check(
            "freshness_detected",
            freshness.status == ActionStatus.SUCCESS
            and freshness.data.get("freshness_required") is True
            and detect_freshness_required("latest current information"),
            freshness.to_dict(),
        ))

        ranked = runtime.broker.execute(
            "web.rank_sources",
            args={
                "query": "Python documentation 2026",
                "sources": [
                    {"title": "Python docs", "url": "https://docs.python.org/3/", "snippet": "Python documentation 2026"},
                    {"title": "Community answer", "url": "https://stackoverflow.com/questions/1", "snippet": "Python answer"},
                ],
            },
        )
        labels = {item["source_quality"] for item in ranked.data.get("sources", [])}
        checks.append(Check(
            "source_ranking_honest_labels",
            ranked.status == ActionStatus.SUCCESS and bool(labels) and labels <= QUALITY_LABELS,
            ranked.to_dict(),
        ))

        runtime.web_search.search = lambda query, limit=None: [  # type: ignore[method-assign]
            SearchResult(
                title="Python documentation",
                url="https://docs.python.org/3/",
                snippet="Official Python documentation.",
                source="docs",
                published_at="2026-01-15",
            )
        ]
        runtime.web_research.page_reader = lambda url, max_chars=2400: PageReadResult(  # type: ignore[assignment]
            url=url,
            text="Python documentation describes the language and standard library.",
            content_type="text/html",
            partial=False,
        )
        runtime.web_research.url_validator = lambda url: url  # type: ignore[assignment]
        completed = runtime.broker.execute("web.research", args={"query": "current Python documentation"})
        completed_fields = {
            "status",
            "query",
            "summary",
            "key_points",
            "sources",
            "citations",
            "freshness_notes",
            "confidence",
            "missing_configuration",
            "errors",
            "suggested_next_step",
        }
        checks.append(Check(
            "mocked_research_completed_with_sources",
            completed.status == ActionStatus.SUCCESS
            and completed_fields <= set(completed.data)
            and completed.data.get("sources", [])[0]["url"] == "https://docs.python.org/3/"
            and completed.data.get("citations", [])[0]["url"] == "https://docs.python.org/3/"
            and "Źródła:" in completed.message,
            completed.to_dict(),
        ))

        checks.append(Check(
            "quality_classifier_conservative",
            classify_source_quality("https://docs.python.org/3/") == "official"
            and classify_source_quality("https://unknown.example/article") == "unknown",
            {"labels": sorted(QUALITY_LABELS)},
        ))

    unsafe_samples = ["http://localhost", "http://10.0.0.1", "http://169.254.169.254/latest/meta-data"]
    blocked: list[str] = []
    for url in unsafe_samples:
        try:
            validate_public_url(url)
        except ValueError:
            blocked.append(url)
    checks.append(Check("ssrf_protections_preserved", blocked == unsafe_samples, {"blocked": blocked}))

    phase_files = [
        root / "jarvis" / "internet" / "research_agent.py",
        root / "jarvis" / "tools" / "web_research.py",
        root / "tools" / "check_web_research_agent.py",
    ]
    private_paths = [str(path.relative_to(root)) for path in phase_files if "C:\\Users\\" in path.read_text(encoding="utf-8")]
    checks.append(Check("no_private_paths_in_phase_files", not private_paths, {"files": private_paths}))
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description="Check A.R.I.S. Phase 3A Web Research Agent.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_web_research_checks(Path(args.root).resolve())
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
        print(f"A.R.I.S. Web Research Agent Phase 3A: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
