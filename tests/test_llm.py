"""Unit tests for LLM review models and the Mistral review provider."""

from __future__ import annotations

import json
from typing import Any

import aiohttp
import pytest
from custom_components.ha_update_guardian.context import SetupContext
from custom_components.ha_update_guardian.llm import (
    MistralReviewProvider,
    ReviewError,
    RiskSeverity,
    build_review_prompt,
    parse_review_json,
)
from custom_components.ha_update_guardian.models import PendingUpdate, UpdateLayer
from custom_components.ha_update_guardian.sources.models import FeedbackItem, UpdateEvidence


class _FakeResponse:
    def __init__(self, *, status: int = 200, payload: Any = None, text: str = "") -> None:
        self.status = status
        self._payload = payload
        self._text = text

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def json(self, content_type: Any = None) -> Any:
        return self._payload

    async def text(self) -> str:
        return self._text


class _FakeSession:
    def __init__(
        self,
        response: _FakeResponse | None = None,
        *,
        error: Exception | None = None,
    ) -> None:
        self._response = response
        self._error = error
        self.calls: list[dict[str, Any]] = []

    def post(self, url: str, **kwargs: Any) -> _FakeResponse:
        self.calls.append({"url": url, **kwargs})
        if self._error is not None:
            raise self._error
        assert self._response is not None
        return self._response


def _sample_inputs() -> tuple[PendingUpdate, UpdateEvidence, SetupContext]:
    update = PendingUpdate(
        entity_id="update.eve_energy_firmware",
        title="Eve Energy Firmware",
        installed_version="3.1.0",
        latest_version="3.2.0",
        layer=UpdateLayer.MATTER_OTA,
        device_manufacturer="Eve Systems",
        device_model="Eve Energy",
    )
    evidence = UpdateEvidence(
        release_notes="Improves Thread stability and Matter 1.3 reporting.",
        changelog_sparse=False,
        feedback_items=(
            FeedbackItem(
                source="reddit",
                title="Eve Energy 3.2.0 drops off Thread",
                url="https://reddit.com/r/homeassistant/comments/abc",
                snippet="Plug went unavailable twice after upgrading.",
            ),
        ),
    )
    context = SetupContext(
        device_manufacturer="Eve Systems",
        device_model="Eve Energy",
        device_name="Living Room Plug",
        related_entities=("switch.living_room_plug",),
        related_automations=("Night shutdown",),
    )
    return update, evidence, context


def test_parse_review_json_valid_and_markdown_fenced() -> None:
    """Parser handles plain JSON and markdown code fences and normalizes negative feedback."""
    raw = (
        "```json\n"
        + json.dumps(
            {
                "severity": "HIGH",
                "summary": "Users report Thread dropouts after 3.2.0.",
                "breaking_changes": ["Requires re-commissioning in some setups"],
                "negative_feedback": False,
                "negative_feedback_highlights": ["Reddit: plug drops off Thread"],
                "recommended_action": "defer",
            }
        )
        + "\n```"
    )
    review = parse_review_json(raw)

    assert review.severity is RiskSeverity.HIGH
    assert review.negative_feedback is True
    assert review.negative_feedback_highlights == ("Reddit: plug drops off Thread",)
    assert review.breaking_changes == ("Requires re-commissioning in some setups",)
    assert review.recommended_action == "defer"


def test_parse_review_json_errors() -> None:
    """Invalid JSON or missing summary raises ReviewError."""
    with pytest.raises(ReviewError):
        parse_review_json("not json")
    with pytest.raises(ReviewError):
        parse_review_json('{"severity": "low", "summary": ""}')


def test_build_review_prompt_truncates_long_release_notes() -> None:
    """Prompt builder encodes update, context, and evidence and caps release notes length."""
    update, evidence, context = _sample_inputs()
    long_evidence = UpdateEvidence(
        release_notes="x" * 6000,
        changelog_sparse=False,
        feedback_items=evidence.feedback_items,
    )
    payload = json.loads(build_review_prompt(update, long_evidence, context))

    assert payload["update"]["entity_id"] == "update.eve_energy_firmware"
    assert payload["setup_context"]["related_automations"] == ["Night shutdown"]
    assert len(payload["evidence"]["release_notes"]) <= 4003
    assert payload["evidence"]["release_notes"].endswith("...")


async def test_mistral_provider_reviews_update() -> None:
    """MistralReviewProvider sends bearer auth + json_object format and parses the response."""
    review_json = json.dumps(
        {
            "severity": "medium",
            "summary": "Minor Thread stability update with one reported dropout.",
            "breaking_changes": [],
            "negative_feedback": True,
            "negative_feedback_highlights": ["One Reddit user reported Thread dropout"],
            "recommended_action": "defer",
        }
    )
    session = _FakeSession(
        _FakeResponse(
            status=200,
            payload={"choices": [{"message": {"content": review_json}}]},
        )
    )
    provider = MistralReviewProvider(session, "secret-key", model="mistral-small-latest")
    update, evidence, context = _sample_inputs()

    review = await provider.review_update(update, evidence, context)

    assert review.severity is RiskSeverity.MEDIUM
    assert review.negative_feedback is True
    assert review.recommended_action == "defer"
    assert len(session.calls) == 1
    assert session.calls[0]["headers"]["Authorization"] == "Bearer secret-key"
    assert session.calls[0]["json"]["model"] == "mistral-small-latest"
    assert session.calls[0]["json"]["response_format"] == {"type": "json_object"}


async def test_mistral_provider_raises_review_error_on_api_and_network_failures() -> None:
    """HTTP error statuses, client errors, and malformed payloads raise ReviewError."""
    update, evidence, context = _sample_inputs()

    http_err_provider = MistralReviewProvider(
        _FakeSession(_FakeResponse(status=429, text="rate limited")),
        "secret-key",
    )
    with pytest.raises(ReviewError, match="HTTP 429"):
        await http_err_provider.review_update(update, evidence, context)

    net_err_provider = MistralReviewProvider(
        _FakeSession(error=aiohttp.ClientConnectionError("boom")),
        "secret-key",
    )
    with pytest.raises(ReviewError, match="request failed"):
        await net_err_provider.review_update(update, evidence, context)

    bad_shape_provider = MistralReviewProvider(
        _FakeSession(_FakeResponse(status=200, payload={"choices": []})),
        "secret-key",
    )
    with pytest.raises(ReviewError, match="Unexpected Mistral"):
        await bad_shape_provider.review_update(update, evidence, context)
