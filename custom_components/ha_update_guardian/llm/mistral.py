"""Mistral API review provider for Home Assistant update risk analysis."""

from __future__ import annotations

import json
from typing import Any

import aiohttp

from ..const import DEFAULT_MISTRAL_MODEL
from ..context import SetupContext
from ..models import PendingUpdate
from ..sources.models import UpdateEvidence
from .models import ReviewError, UpdateReview, parse_review_json

MISTRAL_CHAT_COMPLETIONS_URL = "https://api.mistral.ai/v1/chat/completions"
DEFAULT_TIMEOUT_SECONDS = 30.0
MAX_RELEASE_NOTES_CHARS = 4000
MAX_FEEDBACK_ITEMS = 10
MAX_FEEDBACK_SNIPPET_CHARS = 300

SYSTEM_PROMPT = (
    "You evaluate Home Assistant, add-on, and Matter/Thread device firmware updates. "
    "Respond with a single JSON object using these exact keys:\n"
    '- "severity": "low" | "medium" | "high"\n'
    '- "summary": concise 1-3 sentence plain-text summary of what changed and key risks\n'
    '- "breaking_changes": array of short strings (empty if none)\n'
    '- "negative_feedback": boolean, true if community reports mention regressions, '
    "crashes, Matter/Thread dropouts, bricking, or broken integrations for this release\n"
    '- "negative_feedback_highlights": array of short strings citing reported issues '
    "(empty if none)\n"
    '- "recommended_action": "install" | "defer" | "skip"\n'
    "Be conservative with critical infrastructure (HA Core/OS, Matter Server, OTBR) "
    "and sparse changelogs. Do not invent facts not present in the input."
)


def build_review_prompt(
    update: PendingUpdate,
    evidence: UpdateEvidence,
    context: SetupContext,
) -> str:
    """Build a compact JSON user prompt from update metadata, evidence, and setup context."""
    notes = (evidence.release_notes or "").strip()
    if len(notes) > MAX_RELEASE_NOTES_CHARS:
        notes = notes[:MAX_RELEASE_NOTES_CHARS].rstrip() + "..."

    feedback = [
        {
            "source": item.source,
            "title": item.title,
            "snippet": item.snippet[:MAX_FEEDBACK_SNIPPET_CHARS],
            "url": item.url,
        }
        for item in evidence.feedback_items[:MAX_FEEDBACK_ITEMS]
    ]

    payload: dict[str, Any] = {
        "update": {
            "entity_id": update.entity_id,
            "title": update.title,
            "layer": str(update.layer),
            "installed_version": update.installed_version,
            "latest_version": update.latest_version,
            "release_url": update.release_url,
        },
        "setup_context": context.to_prompt_dict(),
        "evidence": {
            "changelog_sparse": evidence.changelog_sparse,
            "release_notes": notes or None,
            "dcl_software_version_string": evidence.dcl_software_version_string,
            "dcl_release_notes_url": evidence.dcl_release_notes_url,
            "community_feedback": feedback,
        },
    }
    return json.dumps(payload, ensure_ascii=False)


class MistralReviewProvider:
    """Async ReviewProvider backed by the Mistral Chat Completions API."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        api_key: str,
        *,
        model: str = DEFAULT_MISTRAL_MODEL,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        endpoint: str = MISTRAL_CHAT_COMPLETIONS_URL,
    ) -> None:
        self._session = session
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._endpoint = endpoint

    async def review_update(
        self,
        update: PendingUpdate,
        evidence: UpdateEvidence,
        context: SetupContext,
    ) -> UpdateReview:
        """Send update evidence and setup context to Mistral and parse the review."""
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        body = {
            "model": self._model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_review_prompt(update, evidence, context)},
            ],
        }
        timeout = aiohttp.ClientTimeout(total=self._timeout)

        try:
            async with self._session.post(
                self._endpoint,
                headers=headers,
                json=body,
                timeout=timeout,
            ) as response:
                if response.status >= 400:
                    detail = (await response.text())[:200]
                    raise ReviewError(f"Mistral API returned HTTP {response.status}: {detail}")
                data = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise ReviewError(f"Mistral API request failed: {err}") from err

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as err:
            raise ReviewError("Unexpected Mistral API response shape") from err

        if not isinstance(content, str):
            raise ReviewError("Mistral API returned non-text message content")

        return parse_review_json(content)
