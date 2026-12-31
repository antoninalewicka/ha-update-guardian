"""Persistent state and soak/policy evaluation for HA Update Guardian."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any


class UpdateStatus(StrEnum):
    """Policy evaluation outcome for a pending update."""

    BLOCKED = "blocked"
    SKIPPED_VERSION = "skipped_version"
    DEFERRED = "deferred"
    SOAKING = "soaking"
    READY = "ready"


def _as_utc(dt: datetime) -> datetime:
    """Normalize a datetime to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


@dataclass
class GuardianState:
    """Serializable state tracking soak timestamps and user decisions."""

    first_seen: dict[str, dict[str, str]] = field(default_factory=dict)
    silenced_entities: set[str] = field(default_factory=set)
    blocked_products: set[str] = field(default_factory=set)
    skipped_versions: dict[str, str] = field(default_factory=dict)
    deferred_versions: dict[str, str] = field(default_factory=dict)

    def _get_or_record_first_seen(
        self,
        entity_id: str,
        latest_version: str,
        now: datetime,
    ) -> datetime:
        now_utc = _as_utc(now)
        record = self.first_seen.get(entity_id)
        if record is not None and record.get("version") == latest_version:
            return _as_utc(datetime.fromisoformat(record["seen_at"]))

        self.first_seen[entity_id] = {
            "version": latest_version,
            "seen_at": now_utc.isoformat(),
        }
        return now_utc

    def soak_remaining(
        self,
        entity_id: str,
        latest_version: str,
        *,
        now: datetime,
        soak_days: int,
    ) -> timedelta:
        """Return remaining soak time for an update (zero if soak has elapsed)."""
        if soak_days <= 0:
            return timedelta(0)
        seen_at = self._get_or_record_first_seen(entity_id, latest_version, now)
        elapsed = _as_utc(now) - seen_at
        remaining = timedelta(days=soak_days) - elapsed
        return remaining if remaining > timedelta(0) else timedelta(0)

    def evaluate(
        self,
        entity_id: str,
        latest_version: str,
        *,
        now: datetime,
        soak_days: int,
    ) -> UpdateStatus:
        """Evaluate the current policy status of a pending update."""
        if entity_id in self.blocked_products:
            return UpdateStatus.BLOCKED

        if self.skipped_versions.get(entity_id) == latest_version:
            return UpdateStatus.SKIPPED_VERSION

        if self.deferred_versions.get(entity_id) == latest_version:
            return UpdateStatus.DEFERRED

        if self.soak_remaining(entity_id, latest_version, now=now, soak_days=soak_days) > timedelta(
            0
        ):
            return UpdateStatus.SOAKING

        return UpdateStatus.READY

    def mark_silenced(self, entity_id: str) -> None:
        """Record that Guardian called update.skip on this entity for soaking."""
        self.silenced_entities.add(entity_id)

    def clear_silenced(self, entity_id: str) -> None:
        """Remove native-silence tracking for an entity."""
        self.silenced_entities.discard(entity_id)

    def block_product(self, entity_id: str) -> None:
        """Permanently block all future updates for this entity."""
        self.blocked_products.add(entity_id)
        self.deferred_versions.pop(entity_id, None)

    def unblock_product(self, entity_id: str) -> None:
        """Remove a permanent block for this entity."""
        self.blocked_products.discard(entity_id)

    def skip_version(self, entity_id: str, version: str) -> None:
        """Skip this specific version and wait until a newer version appears."""
        self.skipped_versions[entity_id] = version
        self.deferred_versions.pop(entity_id, None)

    def defer_to_next_batch(self, entity_id: str, version: str) -> None:
        """Skip this version for the current batch and review it again in the next batch."""
        self.deferred_versions[entity_id] = version

    def release_deferred(self) -> int:
        """Release all deferred updates so they are included in the next batch."""
        count = len(self.deferred_versions)
        self.deferred_versions.clear()
        return count

    def to_dict(self) -> dict[str, Any]:
        """Serialize state to a JSON-compatible dictionary."""
        return {
            "first_seen": {k: dict(v) for k, v in self.first_seen.items()},
            "silenced_entities": sorted(self.silenced_entities),
            "blocked_products": sorted(self.blocked_products),
            "skipped_versions": dict(self.skipped_versions),
            "deferred_versions": dict(self.deferred_versions),
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any] | None) -> GuardianState:
        """Deserialize state from a JSON-compatible dictionary."""
        if not raw:
            return cls()
        return cls(
            first_seen={
                str(k): {"version": str(v["version"]), "seen_at": str(v["seen_at"])}
                for k, v in raw.get("first_seen", {}).items()
                if isinstance(v, Mapping) and "version" in v and "seen_at" in v
            },
            silenced_entities={str(x) for x in raw.get("silenced_entities", ())},
            blocked_products={str(x) for x in raw.get("blocked_products", ())},
            skipped_versions={str(k): str(v) for k, v in raw.get("skipped_versions", {}).items()},
            deferred_versions={str(k): str(v) for k, v in raw.get("deferred_versions", {}).items()},
        )
