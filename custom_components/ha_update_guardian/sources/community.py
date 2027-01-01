"""Async community feedback fetchers (GitHub Issues, Reddit, HA Community, web search)."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from .models import FeedbackItem
from .release_notes import DEFAULT_TIMEOUT, USER_AGENT

_LOGGER = logging.getLogger(__name__)

_SNIPPET_MAX_CHARS = 240


def _snippet(text: Any) -> str:
    cleaned = " ".join(str(text or "").split())
    if len(cleaned) <= _SNIPPET_MAX_CHARS:
        return cleaned
    return cleaned[:_SNIPPET_MAX_CHARS].rstrip() + "..."


async def fetch_github_issues(
    session: aiohttp.ClientSession,
    repo: str,
    version: str,
    *,
    limit: int = 5,
) -> list[FeedbackItem]:
    """Search recent GitHub issues mentioning a specific release version."""
    if not repo or not version:
        return []
    url = "https://api.github.com/search/issues"
    params = {
        "q": f'repo:{repo} is:issue "{version}"',
        "sort": "updated",
        "order": "desc",
        "per_page": str(limit),
    }
    headers = {"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"}
    try:
        async with session.get(url, params=params, headers=headers, timeout=DEFAULT_TIMEOUT) as r:
            if r.status != 200:
                return []
            payload: dict[str, Any] = await r.json()
            items: list[FeedbackItem] = []
            for issue in payload.get("items", [])[:limit]:
                title = str(issue.get("title") or "").strip()
                html_url = str(issue.get("html_url") or "").strip()
                if not title or not html_url:
                    continue
                items.append(
                    FeedbackItem(
                        source="github_issues",
                        title=title,
                        url=html_url,
                        snippet=_snippet(issue.get("body")),
                        created_at=str(issue.get("created_at") or "") or None,
                    )
                )
            return items
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        _LOGGER.debug("GitHub issues search failed for %s %s: %s", repo, version, err)
        return []


async def fetch_reddit_feedback(
    session: aiohttp.ClientSession,
    query: str,
    *,
    subreddit: str = "homeassistant",
    limit: int = 5,
) -> list[FeedbackItem]:
    """Search recent Reddit posts for community feedback on an update."""
    if not query.strip():
        return []
    url = f"https://www.reddit.com/r/{subreddit}/search.json"
    params = {"q": query, "restrict_sr": "1", "sort": "new", "limit": str(limit)}
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    try:
        async with session.get(url, params=params, headers=headers, timeout=DEFAULT_TIMEOUT) as r:
            if r.status != 200:
                return []
            payload: dict[str, Any] = await r.json()
            children = payload.get("data", {}).get("children", [])
            items: list[FeedbackItem] = []
            for child in children[:limit]:
                post = child.get("data", {})
                title = str(post.get("title") or "").strip()
                permalink = str(post.get("permalink") or "").strip()
                if not title or not permalink:
                    continue
                items.append(
                    FeedbackItem(
                        source="reddit",
                        title=title,
                        url=f"https://www.reddit.com{permalink}",
                        snippet=_snippet(post.get("selftext")),
                    )
                )
            return items
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        _LOGGER.debug("Reddit search failed for %r: %s", query, err)
        return []


async def fetch_ha_community_feedback(
    session: aiohttp.ClientSession,
    query: str,
    *,
    limit: int = 5,
) -> list[FeedbackItem]:
    """Search the Home Assistant Community Discourse forum for update discussions."""
    if not query.strip():
        return []
    url = "https://community.home-assistant.io/search.json"
    params = {"q": query}
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    try:
        async with session.get(url, params=params, headers=headers, timeout=DEFAULT_TIMEOUT) as r:
            if r.status != 200:
                return []
            payload: dict[str, Any] = await r.json()
            blurbs_by_topic: dict[int, str] = {}
            for post in payload.get("posts", []):
                topic_id = post.get("topic_id")
                if isinstance(topic_id, int) and topic_id not in blurbs_by_topic:
                    blurbs_by_topic[topic_id] = _snippet(post.get("blurb"))

            items: list[FeedbackItem] = []
            for topic in payload.get("topics", [])[:limit]:
                topic_id = topic.get("id")
                title = str(topic.get("title") or "").strip()
                slug = str(topic.get("slug") or "").strip()
                if not isinstance(topic_id, int) or not title or not slug:
                    continue
                items.append(
                    FeedbackItem(
                        source="ha_community",
                        title=title,
                        url=f"https://community.home-assistant.io/t/{slug}/{topic_id}",
                        snippet=blurbs_by_topic.get(topic_id, ""),
                        created_at=str(topic.get("created_at") or "") or None,
                    )
                )
            return items
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        _LOGGER.debug("HA Community search failed for %r: %s", query, err)
        return []


async def fetch_web_search_feedback(
    session: aiohttp.ClientSession,
    query: str,
    *,
    brave_api_key: str | None = None,
    limit: int = 5,
) -> list[FeedbackItem]:
    """Optional web search via Brave Search API when an API key is configured."""
    api_key = (brave_api_key or "").strip()
    if not api_key or not query.strip():
        return []
    url = "https://api.search.brave.com/res/v1/web/search"
    params = {"q": query, "count": str(limit)}
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
        "X-Subscription-Token": api_key,
    }
    try:
        async with session.get(url, params=params, headers=headers, timeout=DEFAULT_TIMEOUT) as r:
            if r.status != 200:
                return []
            payload: dict[str, Any] = await r.json()
            results = payload.get("web", {}).get("results", [])
            items: list[FeedbackItem] = []
            for entry in results[:limit]:
                title = str(entry.get("title") or "").strip()
                result_url = str(entry.get("url") or "").strip()
                if not title or not result_url:
                    continue
                items.append(
                    FeedbackItem(
                        source="web_search",
                        title=title,
                        url=result_url,
                        snippet=_snippet(entry.get("description")),
                    )
                )
            return items
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        _LOGGER.debug("Web search failed for %r: %s", query, err)
        return []
