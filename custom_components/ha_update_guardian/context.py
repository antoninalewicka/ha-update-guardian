"""Privacy-safe Home Assistant setup context collector for LLM update reviews."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Any, Protocol

from .models import PendingUpdate, UpdateLayer

MAX_RELATED_ENTITIES = 20
MAX_RELATED_AUTOMATIONS = 20
MAX_DEVICE_MODELS = 30


class DeviceEntryLike(Protocol):
    """Minimal protocol matching a Home Assistant DeviceEntry."""

    id: str
    manufacturer: str | None
    model: str | None
    name: str | None


class EntityEntryLike(Protocol):
    """Minimal protocol matching a Home Assistant RegistryEntry."""

    entity_id: str
    device_id: str | None


@dataclass(frozen=True, slots=True)
class SetupContext:
    """Sanitized local HA setup context safe to include in an external LLM prompt."""

    device_manufacturer: str | None = None
    device_model: str | None = None
    device_name: str | None = None
    related_entities: tuple[str, ...] = ()
    related_automations: tuple[str, ...] = ()
    installed_device_models: tuple[str, ...] = ()

    def to_prompt_dict(self) -> dict[str, Any]:
        """Return a compact, secret-free dictionary for LLM review prompts."""
        return {
            "device_manufacturer": self.device_manufacturer,
            "device_model": self.device_model,
            "device_name": self.device_name,
            "related_entities": list(self.related_entities),
            "related_automations": list(self.related_automations),
            "installed_device_models": list(self.installed_device_models),
        }


def enrich_update_with_device(
    update: PendingUpdate,
    device: DeviceEntryLike | None,
) -> PendingUpdate:
    """Fill missing manufacturer/model on PendingUpdate from its DeviceEntry."""
    if device is None:
        return update
    manufacturer = update.device_manufacturer or (device.manufacturer or "").strip() or None
    model = update.device_model or (device.model or "").strip() or None
    if manufacturer == update.device_manufacturer and model == update.device_model:
        return update
    return replace(update, device_manufacturer=manufacturer, device_model=model)


def _format_device_model(device: DeviceEntryLike) -> str | None:
    parts = [p.strip() for p in (device.manufacturer, device.model) if p and p.strip()]
    return " ".join(parts) if parts else None


def collect_setup_context(
    update: PendingUpdate,
    *,
    devices: Mapping[str, DeviceEntryLike],
    entities: Iterable[EntityEntryLike],
    automation_entity_refs: Mapping[str, Iterable[str]] | None = None,
) -> tuple[PendingUpdate, SetupContext]:
    """Collect sanitized device, entity, and automation context for an update."""
    entity_list = list(entities)
    target_device_id: str | None = None
    for entry in entity_list:
        if entry.entity_id == update.entity_id:
            target_device_id = entry.device_id
            break

    device = devices.get(target_device_id) if target_device_id else None
    enriched = enrich_update_with_device(update, device)

    related_entities: list[str] = []
    if target_device_id:
        for entry in entity_list:
            if entry.device_id == target_device_id and entry.entity_id != update.entity_id:
                related_entities.append(entry.entity_id)
    related_entities = sorted(set(related_entities))[:MAX_RELATED_ENTITIES]

    watched_ids = {update.entity_id, *related_entities}
    related_automations: list[str] = []
    if automation_entity_refs:
        for automation_name, referenced_ids in automation_entity_refs.items():
            if watched_ids.intersection(referenced_ids):
                related_automations.append(automation_name)
    related_automations = sorted(set(related_automations))[:MAX_RELATED_AUTOMATIONS]

    installed_models: list[str] = []
    if enriched.layer is UpdateLayer.CRITICAL_INFRA:
        models_set = {
            label for dev in devices.values() if (label := _format_device_model(dev)) is not None
        }
        installed_models = sorted(models_set)[:MAX_DEVICE_MODELS]

    context = SetupContext(
        device_manufacturer=enriched.device_manufacturer,
        device_model=enriched.device_model,
        device_name=(device.name or "").strip() or None if device else None,
        related_entities=tuple(related_entities),
        related_automations=tuple(related_automations),
        installed_device_models=tuple(installed_models),
    )
    return enriched, context
