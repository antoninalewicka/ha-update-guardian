"""Watcher for pending Home Assistant update.* entities."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, Protocol

from .classifier import classify_update_layer
from .models import PendingUpdate


class EntityStateLike(Protocol):
    """Minimal protocol matching a Home Assistant State object."""

    entity_id: str
    state: str
    attributes: Mapping[str, Any]


def _parse_int(value: Any) -> int | None:
    """Parse an int or numeric/hex string into an int, returning None on failure."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return int(text, 0)
        except ValueError:
            return None
    return None


def _clean_str(value: Any) -> str | None:
    """Return a stripped non-empty string or None."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def build_pending_update(state: EntityStateLike) -> PendingUpdate | None:
    """Convert an update.* state into a PendingUpdate if an update is available."""
    if not state.entity_id.startswith("update.") or state.state != "on":
        return None

    attrs = state.attributes
    latest_version = _clean_str(attrs.get("latest_version"))
    if latest_version is None:
        return None

    installed_version = _clean_str(attrs.get("installed_version"))
    if installed_version == latest_version:
        return None

    title = (
        _clean_str(attrs.get("title")) or _clean_str(attrs.get("friendly_name")) or state.entity_id
    )
    vendor_id = _parse_int(attrs.get("vendor_id"))
    product_id = _parse_int(attrs.get("product_id"))
    platform = _clean_str(attrs.get("platform"))

    layer = classify_update_layer(
        state.entity_id,
        title,
        platform=platform,
        vendor_id=vendor_id,
        product_id=product_id,
    )
    return PendingUpdate(
        entity_id=state.entity_id,
        title=title,
        installed_version=installed_version,
        latest_version=latest_version,
        layer=layer,
        release_url=_clean_str(attrs.get("release_url")),
        release_summary=_clean_str(attrs.get("release_summary")),
        device_manufacturer=_clean_str(attrs.get("manufacturer")),
        device_model=_clean_str(attrs.get("model")),
        vendor_id=vendor_id,
        product_id=product_id,
    )


class UpdateWatcher:
    """Collects pending update.* entities and deduplicates seen versions."""

    def __init__(self) -> None:
        self._seen: set[tuple[str, str]] = set()

    def collect_pending(self, states: Iterable[EntityStateLike]) -> list[PendingUpdate]:
        """Return all currently pending updates from the given states."""
        pending: list[PendingUpdate] = []
        for state in states:
            update = build_pending_update(state)
            if update is not None:
                pending.append(update)
        return pending

    def collect_new(self, states: Iterable[EntityStateLike]) -> list[PendingUpdate]:
        """Return pending updates not seen yet and prune resolved ones."""
        pending = self.collect_pending(states)
        active_keys = {item.version_key for item in pending}
        self._seen &= active_keys

        new_updates: list[PendingUpdate] = []
        for item in pending:
            if item.version_key not in self._seen:
                self._seen.add(item.version_key)
                new_updates.append(item)
        return new_updates

    def forget(self, entity_id: str) -> None:
        """Remove tracked version keys for a specific entity."""
        self._seen = {key for key in self._seen if key[0] != entity_id}
