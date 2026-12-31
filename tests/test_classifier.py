"""Tests for update layer classification."""

from __future__ import annotations

import pytest
from custom_components.ha_update_guardian.classifier import classify_update_layer
from custom_components.ha_update_guardian.models import UpdateLayer


@pytest.mark.parametrize(
    ("entity_id", "title", "platform"),
    [
        ("update.home_assistant_core_update", "Home Assistant Core", "hassio"),
        ("update.home_assistant_operating_system_update", "Home Assistant OS", "hassio"),
        ("update.home_assistant_supervisor_update", None, "hassio"),
        ("update.matter_server_update", "Matter Server", "matter"),
        ("update.openthread_border_router_update", "OpenThread Border Router", "hassio"),
        ("update.otbr_addon", "OTBR", "hassio"),
        ("update.custom_addon", "Open Thread Border Router", "hassio"),
    ],
)
def test_classify_critical_infra_takes_precedence(
    entity_id: str,
    title: str | None,
    platform: str,
) -> None:
    """Core, OS, Supervisor, Matter Server and OTBR classify as critical_infra."""
    assert (
        classify_update_layer(entity_id, title, platform=platform, vendor_id=4476)
        is UpdateLayer.CRITICAL_INFRA
    )


@pytest.mark.parametrize(
    ("entity_id", "title", "kwargs"),
    [
        ("update.living_room_trv_firmware", "IKEA TRV", {"platform": "matter"}),
        ("update.hue_bulb_firmware", "Philips Hue", {"vendor_id": 4107}),
        ("update.bedroom_sensor_firmware", "Sensor", {"product_id": 12}),
        ("update.matter_plug_firmware", "Smart Plug", {}),
    ],
)
def test_classify_matter_ota(
    entity_id: str,
    title: str,
    kwargs: dict[str, object],
) -> None:
    """Matter platform, DCL IDs or matter entity token classify as matter_ota."""
    assert classify_update_layer(entity_id, title, **kwargs) is UpdateLayer.MATTER_OTA  # type: ignore[arg-type]


def test_classify_general_updates() -> None:
    """HACS and other non-Matter, non-infra updates classify as general."""
    assert (
        classify_update_layer("update.hacs_update", "HACS", platform="hacs") is UpdateLayer.GENERAL
    )
    assert classify_update_layer("update.adaptive_lighting_update", "Adaptive Lighting") is (
        UpdateLayer.GENERAL
    )
