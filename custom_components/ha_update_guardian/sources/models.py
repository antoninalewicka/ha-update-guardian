"""Data models for fetched release notes, Matter DCL metadata, and community feedback."""

from __future__ import annotations

from dataclasses import dataclass, field

SPARSE_CHANGELOG_MIN_CHARS = 40


def is_changelog_sparse(text: str | None) -> bool:
    """Return True when release notes are missing or too short to be informative."""
    if text is None:
        return True
    cleaned = " ".join(text.split())
    return len(cleaned) < SPARSE_CHANGELOG_MIN_CHARS


@dataclass(frozen=True, slots=True)
class FeedbackItem:
    """Single community feedback item from GitHub, Reddit, HA forum, or web search."""

    source: str
    title: str
    url: str
    snippet: str = ""
    created_at: str | None = None


@dataclass(frozen=True, slots=True)
class UpdateEvidence:
    """Aggregated release notes, Matter DCL info, and community feedback for an update."""

    release_notes: str | None = None
    dcl_release_notes_url: str | None = None
    dcl_software_version_string: str | None = None
    changelog_sparse: bool = True
    feedback_items: tuple[FeedbackItem, ...] = field(default_factory=tuple)
