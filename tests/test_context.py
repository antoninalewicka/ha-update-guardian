"""Unit tests for privacy-safe HA setup context collection."""

from __future__ import annotations

from dataclasses import dataclass

from custom_components.ha_update_guardian.context import (
    collect_setup_context,
    enrich_update_with_device,
)
from custom_components.ha_update_guardian.models import PendingUpdate, UpdateLayer


@dataclass
class _FakeDevice:
    id: str
    manufacturer: str | None = None
    model: str | None = None
    name: str | None = None


@dataclass
class _FakeEntity:
    entity_id: str
    device_id: str | None = None


def _make_update(
    *,
    entity_id: str = "update.eve_energy_firmware",
    layer: UpdateLayer = UpdateLayer.MATTER_OTA,
    manufacturer: str | None = None,
    model: str | None = None,
) -> PendingUpdate:
    return PendingUpdate(
        entity_id=entity_id,
        title="Eve Energy Firmware",
        installed_version="3.1.0",
        latest_version="3.2.0",
        layer=layer,
        device_manufacturer=manufacturer,
        device_model=model,
    )


def test_enrich_update_fills_missing_manufacturer_and_model() -> None:
    """Device Registry values populate missing manufacturer/model without overwriting existing."""
    device = _FakeDevice(id="dev-1", manufacturer="Eve Systems", model="Eve Energy")
    enriched = enrich_update_with_device(_make_update(), device)

    assert enriched.device_manufacturer == "Eve Systems"
    assert enriched.device_model == "Eve Energy"

    already_set = _make_update(manufacturer="Custom", model="Model X")
    assert enrich_update_with_device(already_set, device) is already_set
    assert enrich_update_with_device(already_set, None) is already_set


def test_collect_setup_context_gathers_device_entities_and_automations() -> None:
    """Collector returns sibling entities and referencing automations, excluding other devices."""
    devices = {
        "dev-1": _FakeDevice(
            id="dev-1",
            manufacturer="Eve Systems",
            model="Eve Energy",
            name="Living Room Plug",
        ),
        "dev-2": _FakeDevice(
            id="dev-2",
            manufacturer="Aqara",
            model="FP2",
            name="Hallway Sensor",
        ),
    }
    entities = [
        _FakeEntity("update.eve_energy_firmware", "dev-1"),
        _FakeEntity("switch.living_room_plug", "dev-1"),
        _FakeEntity("sensor.living_room_plug_power", "dev-1"),
        _FakeEntity("binary_sensor.hallway_presence", "dev-2"),
    ]
    automations = {
        "Turn off plug at night": ["switch.living_room_plug"],
        "Hallway light": ["binary_sensor.hallway_presence"],
    }

    enriched, ctx = collect_setup_context(
        _make_update(),
        devices=devices,
        entities=entities,
        automation_entity_refs=automations,
    )

    assert enriched.device_manufacturer == "Eve Systems"
    assert enriched.device_model == "Eve Energy"
    assert ctx.device_name == "Living Room Plug"
    assert ctx.related_entities == (
        "sensor.living_room_plug_power",
        "switch.living_room_plug",
    )
    assert ctx.related_automations == ("Turn off plug at night",)
    assert ctx.installed_device_models == ()

    prompt_dict = ctx.to_prompt_dict()
    assert set(prompt_dict) == {
        "device_manufacturer",
        "device_model",
        "device_name",
        "related_entities",
        "related_automations",
        "installed_device_models",
    }


def test_collect_setup_context_includes_device_models_for_critical_infra() -> None:
    """Critical infra updates include sorted deduplicated device models from the HA installation."""
    devices = {
        "dev-1": _FakeDevice(id="dev-1", manufacturer="Eve", model="Eve Energy"),
        "dev-2": _FakeDevice(id="dev-2", manufacturer="Eve", model="Eve Energy"),
        "dev-3": _FakeDevice(id="dev-3", manufacturer="Aqara", model="U200"),
        "dev-4": _FakeDevice(id="dev-4", manufacturer="  ", model=None),
    }
    update = _make_update(
        entity_id="update.matter_server_update",
        layer=UpdateLayer.CRITICAL_INFRA,
    )

    _, ctx = collect_setup_context(update, devices=devices, entities=[])

    assert ctx.installed_device_models == ("Aqara U200", "Eve Eve Energy")
