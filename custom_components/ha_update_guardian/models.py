"""Data models for pending Home Assistant updates."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class UpdateLayer(StrEnum):
    """Classification layer for a Home Assistant update entity."""

    MATTER_OTA = "matter_ota"
    CRITICAL_INFRA = "critical_infra"
    GENERAL = "general"


@dataclass(frozen=True, slots=True)
class PendingUpdate:
    """Snapshot of a pending update.* entity."""

    entity_id: str
    title: str
    installed_version: str | None
    latest_version: str
    layer: UpdateLayer
    release_url: str | None = None
    release_summary: str | None = None
    device_manufacturer: str | None = None
    device_model: str | None = None
    vendor_id: int | None = None
    product_id: int | None = None

    @property
    def version_key(self) -> tuple[str, str]:
        """Return a stable key identifying this entity and target version."""
        return (self.entity_id, self.latest_version)
