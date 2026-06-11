from __future__ import annotations

from pathlib import Path

from jarvis.backend.action_types import ActionStatus
from jarvis.backend.orchestrator import create_runtime
from jarvis.internet.page_reader import PageReadResult
from jarvis.internet.research_agent import detect_freshness_required
from jarvis.internet.source_ranker import QUALITY_LABELS
from jarvis.internet.web_search import SearchResult
from tools.check_web_research_agent import run_web_research_checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_web_research_checker_passes() -> None:
    failures = [item.to_dict() for item in run_web_research_checks(PROJECT_ROOT) if not item.passed]
    assert failures == []


def test_missing_provider_returns_not_configured_without_sources(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)

    result = runtime.broker.execute("web.research", args={"query": "fresh local AI news"})

    assert result.status == ActionStatus.NOT_CONFIGURED
    assert result.data["sources"] == []
    assert result.data["citations"] == []
    assert result.data["missing_configuration"] == ["SearXNG"]


def test_mocked_research_returns_real_source_structure(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.web_search.search = lambda query, limit=None: [  # type: ignore[method-assign]
        SearchResult(
            title="Microsoft Learn",
            url="https://learn.microsoft.com/windows/",
            snippet="Windows documentation.",
            source="docs",
            published_at="2026-02-01",
        )
    ]
    runtime.web_research.page_reader = lambda url, max_chars=2400: PageReadResult(  # type: ignore[assignment]
        url=url,
        text="Microsoft Learn contains Windows documentation used by this test.",
        content_type="text/html",
        partial=False,
    )
    runtime.web_research.url_validator = lambda url: url  # type: ignore[assignment]

    result = runtime.broker.execute("web.research", args={"query": "current Windows documentation"})

    assert result.status == ActionStatus.SUCCESS
    assert result.data["sources"][0]["url"] == "https://learn.microsoft.com/windows/"
    assert result.data["sources"][0]["fetched_at"]
    assert result.data["citations"][0]["url"] == "https://learn.microsoft.com/windows/"
    assert "Źródła:" in result.message


def test_failed_page_fetch_is_partial_not_fake_ok(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.web_search.search = lambda query, limit=None: [  # type: ignore[method-assign]
        SearchResult(title="Result", url="https://example.com/item", snippet="Search snippet.")
    ]
    runtime.web_research.page_reader = lambda *_args, **_kwargs: (_ for _ in ()).throw(TimeoutError("timeout"))  # type: ignore[assignment]
    runtime.web_research.url_validator = lambda url: url  # type: ignore[assignment]

    result = runtime.broker.execute("web.research", args={"query": "example item"})

    assert result.status == ActionStatus.PARTIAL
    assert result.data["errors"]
    assert result.data["sources"][0]["fetched_at"] is None


def test_unsafe_page_read_is_blocked(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    result = runtime.broker.execute("web.read_page", args={"url": "http://127.0.0.1/private"})
    assert result.status == ActionStatus.ERROR
    assert result.data["page_read"] is False


def test_private_provider_result_is_not_used_or_cited(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    runtime.web_search.search = lambda query, limit=None: [  # type: ignore[method-assign]
        SearchResult(title="Internal result", url="http://127.0.0.1/private", snippet="Must not be cited.")
    ]

    result = runtime.broker.execute("web.research", args={"query": "internal result"})

    assert result.status == ActionStatus.PARTIAL
    assert result.data["sources"][0]["used_in_answer"] is False
    assert result.data["citations"] == []


def test_freshness_and_source_ranking_are_deterministic(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    assert detect_freshness_required("sprawdź najnowsze informacje dzisiaj") is True
    result = runtime.broker.execute(
        "web.rank_sources",
        args={
            "query": "Python current documentation",
            "sources": [
                {"title": "Docs", "url": "https://docs.python.org/3/", "snippet": "Current Python docs"},
                {"title": "Unknown", "url": "https://unknown.example/post", "snippet": "Python post"},
            ],
        },
    )
    assert result.status == ActionStatus.SUCCESS
    assert {item["source_quality"] for item in result.data["sources"]} <= QUALITY_LABELS


def test_required_natural_commands_route_without_llm(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    expected = {
        "zrób research o Pythonie": "web.research",
        "znajdź mi Python w internecie": "web.research",
        "sprawdź świeże informacje o Pythonie": "web.research",
        "porównaj źródła o Pythonie": "web.research",
        "przeczytaj i streść tę stronę: https://example.com": "web.read_page",
    }
    for command, tool_name in expected.items():
        parsed = runtime.ncu.parse(command)
        assert parsed.actions[0].tool_name == tool_name


def test_missing_research_topic_requests_smallest_clarification(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    for command in ["czy to jest aktualne?", "znajdź rozwiązanie tego błędu"]:
        result = runtime.handle_user_input(command)
        assert result["status"] == "PARTIAL"
        assert result["module"] == "agent_brain"
        assert "Podaj temat researchu lub pytanie." in result["details"]["missing"]
