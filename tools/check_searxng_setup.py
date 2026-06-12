from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.config import JarvisConfig
from jarvis.backend.orchestrator import create_runtime
from jarvis.internet.page_reader import validate_public_url
from jarvis.internet.web_search import WebSearchProvider
from tools.check_live_web_research import run_live_web_research


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def run_searxng_setup_checks(root: Path) -> list[Check]:
    docs = root / "docs" / "SEARXNG_SETUP.md"
    env_example = root / ".env.example"
    setup_script = root / "scripts" / "setup_searxng_env.cmd"
    check_script = root / "scripts" / "check_searxng.cmd"
    required = [docs, env_example, setup_script, check_script]
    checks = [
        Check(
            "setup_files_exist",
            all(path.exists() for path in required),
            {"missing": [str(path.relative_to(root)) for path in required if not path.exists()]},
        )
    ]
    if not all(path.exists() for path in required):
        return checks

    docs_text = docs.read_text(encoding="utf-8")
    env_text = env_example.read_text(encoding="utf-8")
    script_text = setup_script.read_text(encoding="utf-8")
    check_text = check_script.read_text(encoding="utf-8")
    lower_script = script_text.casefold()
    forbidden_script_markers = [
        "setx ",
        "docker run",
        "docker compose",
        "winget ",
        "choco ",
        "net start",
        "sc.exe ",
        "new-netfirewallrule",
    ]
    found_forbidden = [marker for marker in forbidden_script_markers if marker in lower_script]
    urls = re.findall(r"https?://[^\s\"']+", script_text)
    nonlocal_urls = [
        url
        for url in urls
        if (urlparse(url).hostname or "").casefold() not in {"127.0.0.1", "localhost"}
    ]
    checks.extend(
        [
            Check("env_example_documents_provider", "ARIS_SEARXNG_URL=" in env_text, {"path": ".env.example"}),
            Check(
                "setup_script_session_only",
                not found_forbidden
                and "current cmd session" in lower_script
                and "set \"aris_searxng_url=" in lower_script,
                {"forbidden_markers": found_forbidden},
            ),
            Check("setup_script_no_public_provider", not nonlocal_urls, {"urls": urls, "nonlocal_urls": nonlocal_urls}),
            Check(
                "check_script_calls_live_checker",
                "tools\\check_live_web_research.py" in check_text,
                {"path": "scripts/check_searxng.cmd"},
            ),
            Check(
                "docs_cover_manual_windows_setup",
                all(
                    marker in docs_text
                    for marker in [
                        "Docker Desktop",
                        "127.0.0.1:8080",
                        "ARIS_SEARXNG_URL",
                        "SKIPPED_LIVE",
                        "Connection Refused",
                        "HTML or Error Instead of JSON",
                    ]
                ),
                {"path": "docs/SEARXNG_SETUP.md"},
            ),
        ]
    )

    with patch.dict(os.environ, {"ARIS_SEARXNG_URL": "", "SEARXNG_URL": ""}):
        local_provider = WebSearchProvider(JarvisConfig(root, {"web_search": {"searxng_url": "http://127.0.0.1:8080"}}))
        credential_provider = WebSearchProvider(
            JarvisConfig(root, {"web_search": {"searxng_url": "http://user:secret@127.0.0.1:8080"}})
        )
        credentials = credential_provider.provider_status(probe=True)
    checks.append(
        Check(
            "provider_config_safety",
            local_provider.provider_name == "searxng"
            and credentials["status"] == "FAILED"
            and "credentials" in credentials["error"],
            {"local_provider": local_provider.provider_name, "credential_status": credentials},
        )
    )

    blocked = False
    try:
        validate_public_url("http://127.0.0.1:8080/private")
    except ValueError:
        blocked = True
    checks.append(Check("page_reader_still_blocks_localhost", blocked, {"blocked": blocked}))

    with tempfile.TemporaryDirectory(prefix="aris-searxng-setup-") as tmp:
        runtime = create_runtime(Path(tmp))
        required_tools = {
            "web.setup_searxng_help",
            "web.check_searxng",
            "web.live_research_verify",
            "web.provider_config_status",
        }
        missing_tools = sorted(required_tools - runtime.tools.names())
        live = run_live_web_research(Path(tmp))
        routed = {
            command: runtime.aris_core().handle_user_input(command).get("capability_id")
            for command in [
                "jak skonfigurować SearXNG",
                "skonfiguruj web research",
                "sprawdź SearXNG",
                "czy internet działa w A.R.I.S.",
                "czemu web research nie działa",
                "ustaw provider researchu",
            ]
        }
        checks.extend(
            [
                Check("phase3c_capabilities_registered", not missing_tools, {"missing": missing_tools}),
                Check(
                    "missing_provider_skips_live_honestly",
                    live["overall_status"] == "PASS" and live["live_status"] == "SKIPPED_LIVE",
                    live,
                ),
                Check(
                    "natural_setup_and_status_commands_route",
                    all(routed.values()) and all(str(value).startswith("web.") for value in routed.values()),
                    routed,
                ),
            ]
        )
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description="Check A.R.I.S. Phase 3C safe local SearXNG setup flow.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_searxng_setup_checks(Path(args.root).resolve())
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
        print(f"A.R.I.S. Local SearXNG Setup Phase 3C: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
