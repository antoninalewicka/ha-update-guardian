"""Structured review models and provider protocol for LLM update risk analysis."""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from ..context import SetupContext
from ..models import PendingUpdate
from ..sources.models import UpdateEvidence


class RiskSeverity(StrEnum):
    """Risk severity level returned by an LLM review."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ReviewError(Exception):
    """Raised when an LLM provider fails to produce a valid review."""


@dataclass(frozen=True, slots=True)
class UpdateReview:
    """Structured risk assessment for a pending Home Assistant update."""

    severity: RiskSeverity
    summary: str
    breaking_changes: tuple[str, ...] = ()
    negative_feedback: bool = False
    negative_feedback_highlights: tuple[str, ...] = ()
    recommended_action: str = "install"


class ReviewProvider(Protocol):
    """Async provider interface for evaluating pending updates."""

    async def review_update(
        self,
        update: PendingUpdate,
        evidence: UpdateEvidence,
        context: SetupContext,
    ) -> UpdateReview:
        """Analyze update evidence and local setup context and return a structured review."""


def _as_str_tuple(value: Any, *, max_items: int = 8) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    items = [str(item).strip() for item in value if str(item).strip()]
    return tuple(items[:max_items])


def parse_review_json(raw_text: str) -> UpdateReview:
    """Parse and validate a JSON string returned by an LLM into an UpdateReview."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 3 and lines[-1].strip().startswith("```"):
            cleaned = "\n".join(lines[1:-1]).strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as err:
        raise ReviewError(f"Invalid JSON from LLM provider: {err}") from err

    if not isinstance(data, dict):
        raise ReviewError("Expected JSON object from LLM provider")

    raw_severity = str(data.get("severity", "medium")).strip().lower()
    try:
        severity = RiskSeverity(raw_severity)
    except ValueError:
        severity = RiskSeverity.MEDIUM

    summary = str(data.get("summary", "")).strip()
    if not summary:
        raise ReviewError("LLM review missing required 'summary' field")

    breaking_changes = _as_str_tuple(data.get("breaking_changes"))
    highlights = _as_str_tuple(data.get("negative_feedback_highlights"))
    negative_feedback = bool(data.get("negative_feedback", False)) or bool(highlights)

    raw_action = str(data.get("recommended_action", "")).strip().lower()
    if raw_action not in {"install", "defer", "skip"}:
        raw_action = "defer" if (severity is RiskSeverity.HIGH or negative_feedback) else "install"

    return UpdateReview(
        severity=severity,
        summary=summary,
        breaking_changes=breaking_changes,
        negative_feedback=negative_feedback,
        negative_feedback_highlights=highlights,
        recommended_action=raw_action,
    )
