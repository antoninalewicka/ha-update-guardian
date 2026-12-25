"""Test configuration and lightweight Home Assistant stubs."""

from __future__ import annotations

import sys
import types
from typing import Any


class _AbortFlow(Exception):
    """Raised when a config flow aborts."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class _StubConfigFlow:
    """Minimal ConfigFlow stub for unit testing without full HA runtime."""

    def __init_subclass__(cls, domain: str | None = None, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        cls.domain = domain

    def __init__(self) -> None:
        self._unique_id: str | None = None
        self._configured_ids: set[str] = set()

    async def async_set_unique_id(self, unique_id: str) -> None:
        self._unique_id = unique_id

    def _abort_if_unique_id_configured(self) -> None:
        if self._unique_id and self._unique_id in self._configured_ids:
            raise _AbortFlow("already_configured")

    def async_show_form(
        self,
        *,
        step_id: str,
        data_schema: Any = None,
        errors: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        return {
            "type": "form",
            "step_id": step_id,
            "data_schema": data_schema,
            "errors": errors or {},
        }

    def async_create_entry(self, *, title: str, data: dict[str, Any]) -> dict[str, Any]:
        return {"type": "create_entry", "title": title, "data": data}


def _install_ha_stubs() -> None:
    """Install minimal homeassistant.config_entries stub if HA is not installed."""
    if "homeassistant" in sys.modules:
        return

    ha_mod = types.ModuleType("homeassistant")
    ce_mod = types.ModuleType("homeassistant.config_entries")
    ce_mod.ConfigFlow = _StubConfigFlow  # type: ignore[attr-defined]
    ce_mod.ConfigFlowResult = dict[str, Any]  # type: ignore[attr-defined]
    ha_mod.config_entries = ce_mod  # type: ignore[attr-defined]

    sys.modules["homeassistant"] = ha_mod
    sys.modules["homeassistant.config_entries"] = ce_mod


_install_ha_stubs()
