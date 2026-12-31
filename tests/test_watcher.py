"""Tests for update.* entity watcher and version deduplication."""

from __future__ import annotations

from types import SimpleNamespace

from custom_components.ha_update_guardian.models import UpdateLayer
from custom_components.ha_update_guardian.watcher import UpdateWatcher, build_pending_update


def _state(
    entity_id: str,
    state: str = "on",
    **attributes: object,
) -> SimpleNamespace:
    return SimpleNamespace(entity_id=entity_id, state=state, attributes=attributes)


def test_build_pending_update_ignores_non_update_or_inactive_states() -> None:
    """Non-update entities, off states, missing or matching versions return None."""
    assert build_pending_update(_state("sensor.temp", "on", latest_version="1.0")) is None
    assert build_pending_update(_state("update.hacs", "off", latest_version="2.0")) is None
    assert build_pending_update(_state("update.hacs", "on", installed_version="1.0")) is None
    assert (
        build_pending_update(
            _state("update.hacs", "on", installed_version="2.0", latest_version="2.0")
        )
        is None
    )


def test_build_pending_update_parses_matter_metadata_and_hex_ids() -> None:
    """Matter update attributes and hex vendor/product IDs parse into PendingUpdate."""
    pending = build_pending_update(
        _state(
            "update.ikea_trv_firmware",
            "on",
            friendly_name="Living Room TRV",
            installed_version="1.0.0",
            latest_version="1.1.0",
            platform="matter",
            vendor_id="0x117c",
            product_id="42",
            manufacturer="IKEA",
            model="TRV-1",
            release_url="https://example.com/rel",
        )
    )

    assert pending is not None
    assert pending.title == "Living Room TRV"
    assert pending.layer is UpdateLayer.MATTER_OTA
    assert pending.vendor_id == 0x117C
    assert pending.product_id == 42
    assert pending.device_manufacturer == "IKEA"
    assert pending.device_model == "TRV-1"
    assert pending.release_url == "https://example.com/rel"


def test_watcher_deduplicates_seen_versions_and_detects_bumps() -> None:
    """Watcher emits each (entity_id, latest_version) once until version changes or forgotten."""
    watcher = UpdateWatcher()
    core_v1 = _state(
        "update.home_assistant_core_update",
        "on",
        title="Home Assistant Core",
        installed_version="2026.1.0",
        latest_version="2026.1.1",
    )

    first = watcher.collect_new([core_v1])
    assert len(first) == 1
    assert first[0].layer is UpdateLayer.CRITICAL_INFRA
    assert watcher.collect_new([core_v1]) == []

    # Resolving the update prunes it; a new version or reappearance emits again.
    assert watcher.collect_new([_state("update.home_assistant_core_update", "off")]) == []
    reappeared = watcher.collect_new([core_v1])
    assert len(reappeared) == 1

    watcher.forget("update.home_assistant_core_update")
    assert len(watcher.collect_new([core_v1])) == 1
