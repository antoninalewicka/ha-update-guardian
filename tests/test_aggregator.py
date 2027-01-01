"""Tests for the update evidence aggregator."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from custom_components.ha_update_guardian.models import PendingUpdate, UpdateLayer
from custom_components.ha_update_guardian.sources.aggregator import (
    build_feedback_query,
    collect_update_evidence,
    infer_github_repo,
)
from custom_components.ha_update_guardian.sources.models import FeedbackItem


def test_infer_github_repo_and_query_building() -> None:
    """Repo inference uses release_url first and falls back to known infra entities."""
    core_update = PendingUpdate(
        entity_id="update.home_assistant_core_update",
        title="Home Assistant Core",
        installed_version="2026.1.0",
        latest_version="2026.1.1",
        layer=UpdateLayer.CRITICAL_INFRA,
    )
    assert infer_github_repo(core_update) == "home-assistant/core"
    assert build_feedback_query(core_update) == "Home Assistant Core 2026.1.1"

    trv_update = PendingUpdate(
        entity_id="update.ikea_trv_firmware",
        title="Living Room TRV",
        installed_version="1.0.0",
        latest_version="1.1.0",
        layer=UpdateLayer.MATTER_OTA,
        device_manufacturer="IKEA",
        device_model="TRV-1",
    )
    assert infer_github_repo(trv_update) is None
    assert build_feedback_query(trv_update) == "IKEA TRV-1 firmware 1.1.0"


async def test_collect_update_evidence_fetches_dcl_fallback_and_dedupes_feedback() -> None:
    """Aggregator falls back to Matter DCL release notes URL and deduplicates feedback URLs."""
    update = PendingUpdate(
        entity_id="update.ikea_trv_firmware",
        title="Living Room TRV",
        installed_version="1.0.0",
        latest_version="1.1.0",
        layer=UpdateLayer.MATTER_OTA,
        vendor_id=4476,
        product_id=12,
    )
    dup_item = FeedbackItem(
        source="reddit",
        title="TRV 1.1.0 issue",
        url="https://example.com/thread/1",
    )
    web_dup = FeedbackItem(
        source="web_search",
        title="TRV 1.1.0 issue",
        url="https://example.com/thread/1",
    )
    forum_item = FeedbackItem(
        source="ha_community",
        title="IKEA TRV firmware feedback",
        url="https://community.home-assistant.io/t/ikea-trv/42",
    )

    with (
        patch(
            "custom_components.ha_update_guardian.sources.aggregator.fetch_release_notes",
            new=AsyncMock(
                side_effect=[
                    None,
                    "Detailed DCL release notes fixing valve calibration and battery drain.",
                ]
            ),
        ),
        patch(
            "custom_components.ha_update_guardian.sources.aggregator.fetch_matter_dcl_metadata",
            new=AsyncMock(return_value=("https://ikea.example/notes", "1.1.0")),
        ),
        patch(
            "custom_components.ha_update_guardian.sources.aggregator.fetch_reddit_feedback",
            new=AsyncMock(return_value=[dup_item]),
        ),
        patch(
            "custom_components.ha_update_guardian.sources.aggregator.fetch_ha_community_feedback",
            new=AsyncMock(return_value=[forum_item]),
        ),
        patch(
            "custom_components.ha_update_guardian.sources.aggregator.fetch_web_search_feedback",
            new=AsyncMock(return_value=[web_dup]),
        ),
    ):
        evidence = await collect_update_evidence(None, update, brave_api_key="key")  # type: ignore[arg-type]

    assert evidence.dcl_release_notes_url == "https://ikea.example/notes"
    assert evidence.dcl_software_version_string == "1.1.0"
    assert evidence.changelog_sparse is False
    assert [item.url for item in evidence.feedback_items] == [
        "https://example.com/thread/1",
        "https://community.home-assistant.io/t/ikea-trv/42",
    ]
