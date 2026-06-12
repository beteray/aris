from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.internet.page_reader import is_obviously_unsafe_url


def run_live_web_research(root: Path, query: str = "Python official documentation") -> dict[str, Any]:
    runtime = create_runtime(root)
    provider = runtime.web_search.provider_status(probe=True, query=query)
    if provider["status"] == "NOT_CONFIGURED":
        return {
            "overall_status": "PASS",
            "live_status": "SKIPPED_LIVE",
            "message": "SearXNG is not configured; live web research was not claimed or attempted.",
            "provider": provider,
            "sources": [],
            "citations": [],
            "setup_steps": [
                r'CMD: set "ARIS_SEARXNG_URL=http://127.0.0.1:8080"',
                r'PowerShell: $env:ARIS_SEARXNG_URL = "http://127.0.0.1:8080"',
                r"Verify: .\.venv\Scripts\python.exe tools\check_live_web_research.py",
            ],
        }
    if provider["status"] == "FAILED":
        return {
            "overall_status": "FAIL",
            "live_status": "FAILED",
            "message": "Configured SearXNG did not respond to a real JSON search request.",
            "provider": provider,
            "sources": [],
            "citations": [],
        }

    result = runtime.broker.execute("web.live_smoke_test", args={"query": query})
    sources = result.data.get("sources", [])
    citations = result.data.get("citations", [])
    real_sources = [
        item for item in sources
        if isinstance(item, dict) and not is_obviously_unsafe_url(str(item.get("url", "")))
    ]
    real_citations = [
        item for item in citations
        if isinstance(item, dict) and not is_obviously_unsafe_url(str(item.get("url", "")))
    ]
    passed = result.status == ActionStatus.SUCCESS and bool(real_sources) and bool(real_citations)
    return {
        "overall_status": "PASS" if passed else "FAIL",
        "live_status": "PASS" if passed else result.data.get("live_status", "FAILED"),
        "message": result.message,
        "provider": result.data.get("provider", provider),
        "sources": real_sources,
        "citations": real_citations,
        "tool_result": result.to_dict(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run an explicit live A.R.I.S. SearXNG and web research smoke test.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--query", default="Python official documentation")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    payload = run_live_web_research(Path(args.root).resolve(), args.query)
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"A.R.I.S. Live Web Research: {payload['overall_status']} ({payload['live_status']})")
        print(payload["message"])
        provider = payload["provider"]
        print(f"Provider: {provider['provider']} | URL: {provider['url'] or 'NOT_CONFIGURED'}")
        print(f"Reachable: {provider['reachable']} | Response: {provider['response_time_ms']} ms")
        print(f"Sources: {len(payload['sources'])} | Citations: {len(payload['citations'])}")
        print(f"Next step: {provider['suggested_next_step']}")
        for step in payload.get("setup_steps", []):
            print(step)
    return 0 if payload["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
