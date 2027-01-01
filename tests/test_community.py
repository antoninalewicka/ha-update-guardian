"""Tests for community feedback fetchers."""

from __future__ import annotations

from typing import Any

import aiohttp
from custom_components.ha_update_guardian.sources.community import (
    fetch_github_issues,
    fetch_ha_community_feedback,
    fetch_reddit_feedback,
    fetch_web_search_feedback,
)


class _FakeResponse:
    def __init__(self, status: int = 200, *, json_data: Any = None) -> None:
        self.status = status
        self._json_data = json_data

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def json(self) -> Any:
        return self._json_data


class _FakeSession:
    def __init__(self, response: _FakeResponse | Exception) -> None:
        self._response = response
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def get(self, url: str, **kwargs: Any) -> _FakeResponse:
        self.calls.append((url, kwargs))
        if isinstance(self._response, Exception):
            raise self._response
        return self._response


async def test_fetch_github_issues_parses_results() -> None:
    """GitHub issue search returns FeedbackItems with snippet and URL."""
    session = _FakeSession(
        _FakeResponse(
            200,
            json_data={
                "items": [
                    {
                        "title": "Thread devices offline after 2026.1.0",
                        "html_url": "https://github.com/home-assistant/core/issues/123",
                        "body": "OTBR stopped responding after upgrade.",
                        "created_at": "2026-01-02T10:00:00Z",
                    }
                ]
            },
        )
    )

    items = await fetch_github_issues(session, "home-assistant/core", "2026.1.0")  # type: ignore[arg-type]
    assert len(items) == 1
    assert items[0].source == "github_issues"
    assert items[0].title == "Thread devices offline after 2026.1.0"
    assert items[0].url == "https://github.com/home-assistant/core/issues/123"


async def test_fetch_reddit_feedback_parses_posts() -> None:
    """Reddit JSON search builds full reddit.com URLs and extracts snippets."""
    session = _FakeSession(
        _FakeResponse(
            200,
            json_data={
                "data": {
                    "children": [
                        {
                            "data": {
                                "title": "Anyone seeing Matter disconnects on 2026.1?",
                                "permalink": "/r/homeassistant/comments/abc/matter/",
                                "selftext": "My IKEA TRVs dropped off Thread.",
                            }
                        }
                    ]
                }
            },
        )
    )

    items = await fetch_reddit_feedback(session, "Matter 2026.1")  # type: ignore[arg-type]
    assert len(items) == 1
    assert items[0].source == "reddit"
    assert items[0].url == "https://www.reddit.com/r/homeassistant/comments/abc/matter/"
    assert "IKEA TRVs" in items[0].snippet


async def test_fetch_ha_community_feedback_matches_topic_blurbs() -> None:
    """Discourse JSON search pairs topics with their post blurbs."""
    session = _FakeSession(
        _FakeResponse(
            200,
            json_data={
                "posts": [{"topic_id": 99, "blurb": "Rolling back fixed OTBR."}],
                "topics": [
                    {
                        "id": 99,
                        "title": "OTBR 2.4 regression",
                        "slug": "otbr-2-4-regression",
                        "created_at": "2026-01-03T08:00:00Z",
                    }
                ],
            },
        )
    )

    items = await fetch_ha_community_feedback(session, "OTBR 2.4")  # type: ignore[arg-type]
    assert len(items) == 1
    assert items[0].source == "ha_community"
    assert items[0].url == "https://community.home-assistant.io/t/otbr-2-4-regression/99"
    assert items[0].snippet == "Rolling back fixed OTBR."


async def test_fetch_web_search_feedback_skips_without_key_and_parses_with_key() -> None:
    """Web search makes no HTTP call without an API key and parses results when configured."""
    empty_session = _FakeSession(_FakeResponse(200, json_data={}))
    assert await fetch_web_search_feedback(empty_session, "Matter Server 7.0") == []  # type: ignore[arg-type]
    assert empty_session.calls == []

    session = _FakeSession(
        _FakeResponse(
            200,
            json_data={
                "web": {
                    "results": [
                        {
                            "title": "Matter Server 7.0 issues",
                            "url": "https://example.com/matter-7",
                            "description": "Some users report pairing timeout.",
                        }
                    ]
                }
            },
        )
    )
    items = await fetch_web_search_feedback(
        session,  # type: ignore[arg-type]
        "Matter Server 7.0",
        brave_api_key="brave-key",
    )
    assert len(items) == 1
    assert items[0].source == "web_search"
    assert session.calls[0][1]["headers"]["X-Subscription-Token"] == "brave-key"


async def test_community_fetchers_fail_soft_on_network_errors() -> None:
    """Network errors return empty lists instead of raising."""
    err_session = _FakeSession(aiohttp.ClientError("timeout"))
    assert await fetch_github_issues(err_session, "home-assistant/core", "2026.1") == []  # type: ignore[arg-type]
    assert await fetch_reddit_feedback(err_session, "2026.1") == []  # type: ignore[arg-type]
    assert await fetch_ha_community_feedback(err_session, "2026.1") == []  # type: ignore[arg-type]
    assert (
        await fetch_web_search_feedback(err_session, "2026.1", brave_api_key="key") == []  # type: ignore[arg-type]
    )
