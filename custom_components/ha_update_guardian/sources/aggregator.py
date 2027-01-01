"""Orchestrator that gathers release notes, Matter DCL metadata, and community feedback."""

from __future__ import annotations

import asyncio

import aiohttp

from ..models import PendingUpdate, UpdateLayer
from .community import (
    fetch_github_issues,
    fetch_ha_community_feedback,
    fetch_reddit_feedback,
    fetch_web_search_feedback,
)
from .models import FeedbackItem, UpdateEvidence, is_changelog_sparse
from .release_notes import (
    fetch_matter_dcl_metadata,
    fetch_release_notes,
    parse_github_release_url,
)

_KNOWN_REPOS: tuple[tuple[str, str], ...] = (
    ("home_assistant_core", "home-assistant/core"),
    ("home_assistant_operating_system", "home-assistant/operating-system"),
    ("home_assistant_supervisor", "home-assistant/supervisor"),
    ("matter_server", "home-assistant-libs/python-matter-server"),
    ("openthread_border_router", "home-assistant/addons"),
    ("otbr", "home-assistant/addons"),
)


def infer_github_repo(update: PendingUpdate) -> str | None:
    """Infer owner/repo from release_url or known critical infrastructure entities."""
    if update.release_url:
        parsed = parse_github_release_url(update.release_url)
        if parsed is not None:
            return f"{parsed[0]}/{parsed[1]}"

    normalized_entity = update.entity_id.lower()
    for token, repo in _KNOWN_REPOS:
        if token in normalized_entity:
            return repo
    return None


def build_feedback_query(update: PendingUpdate) -> str:
    """Build a concise search query for community feedback sources."""
    if update.layer is UpdateLayer.MATTER_OTA:
        parts = [p for p in (update.device_manufacturer, update.device_model) if p]
        base = " ".join(parts) if parts else update.title
        return f"{base} firmware {update.latest_version}".strip()
    return f"{update.title} {update.latest_version}".strip()


async def collect_update_evidence(
    session: aiohttp.ClientSession,
    update: PendingUpdate,
    *,
    brave_api_key: str | None = None,
    feedback_limit: int = 5,
) -> UpdateEvidence:
    """Fetch release notes, Matter DCL info, and community feedback concurrently."""
    query = build_feedback_query(update)
    repo = infer_github_repo(update)

    notes_task = fetch_release_notes(
        session,
        update.release_url,
        fallback_summary=update.release_summary,
    )
    dcl_task = fetch_matter_dcl_metadata(
        session,
        update.vendor_id,
        update.product_id,
        update.latest_version,
    )
    gh_task = (
        fetch_github_issues(session, repo, update.latest_version, limit=feedback_limit)
        if repo
        else asyncio.sleep(0, result=[])
    )
    reddit_task = fetch_reddit_feedback(session, query, limit=feedback_limit)
    forum_task = fetch_ha_community_feedback(session, query, limit=feedback_limit)
    web_task = fetch_web_search_feedback(
        session,
        query,
        brave_api_key=brave_api_key,
        limit=feedback_limit,
    )

    (
        release_notes,
        (dcl_notes_url, dcl_version_str),
        gh_items,
        reddit_items,
        forum_items,
        web_items,
    ) = await asyncio.gather(
        notes_task,
        dcl_task,
        gh_task,
        reddit_task,
        forum_task,
        web_task,
    )

    if is_changelog_sparse(release_notes) and dcl_notes_url and dcl_notes_url != update.release_url:
        dcl_notes = await fetch_release_notes(
            session,
            dcl_notes_url,
            fallback_summary=release_notes,
        )
        if dcl_notes:
            release_notes = dcl_notes

    deduped: list[FeedbackItem] = []
    seen_urls: set[str] = set()
    for item in (*gh_items, *reddit_items, *forum_items, *web_items):
        if item.url not in seen_urls:
            seen_urls.add(item.url)
            deduped.append(item)

    return UpdateEvidence(
        release_notes=release_notes,
        dcl_release_notes_url=dcl_notes_url,
        dcl_software_version_string=dcl_version_str,
        changelog_sparse=is_changelog_sparse(release_notes),
        feedback_items=tuple(deduped),
    )
