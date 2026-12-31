"""Layer classifier for Home Assistant update.* entities."""

from __future__ import annotations

from .models import UpdateLayer

CRITICAL_INFRA_ENTITY_TOKENS: tuple[str, ...] = (
    "home_assistant_core",
    "home_assistant_operating_system",
    "home_assistant_supervisor",
    "matter_server",
    "openthread_border_router",
    "otbr",
)

CRITICAL_INFRA_TITLE_TOKENS: tuple[str, ...] = (
    "home assistant core",
    "home assistant operating system",
    "home assistant supervisor",
    "matter server",
    "openthread border router",
    "open thread border router",
    "otbr",
)


def classify_update_layer(
    entity_id: str,
    title: str | None = None,
    *,
    platform: str | None = None,
    vendor_id: int | None = None,
    product_id: int | None = None,
) -> UpdateLayer:
    """Classify an update entity into critical_infra, matter_ota, or general."""
    normalized_entity = entity_id.strip().lower()
    normalized_title = (title or "").strip().lower()
    normalized_platform = (platform or "").strip().lower()

    if any(token in normalized_entity for token in CRITICAL_INFRA_ENTITY_TOKENS) or any(
        token in normalized_title for token in CRITICAL_INFRA_TITLE_TOKENS
    ):
        return UpdateLayer.CRITICAL_INFRA

    if (
        normalized_platform == "matter"
        or vendor_id is not None
        or product_id is not None
        or "matter" in normalized_entity
    ):
        return UpdateLayer.MATTER_OTA

    return UpdateLayer.GENERAL
