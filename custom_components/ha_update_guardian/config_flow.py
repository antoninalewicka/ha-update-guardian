"""Config flow for the HA Update Guardian integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import (
    CONF_AUTO_BACKUP_CRITICAL,
    CONF_MISTRAL_API_KEY,
    CONF_MISTRAL_MODEL,
    CONF_NOTIFY_SERVICE,
    DEFAULT_AUTO_BACKUP_CRITICAL,
    DEFAULT_MISTRAL_MODEL,
    DOMAIN,
    MISTRAL_MODELS,
)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_MISTRAL_API_KEY): str,
        vol.Optional(CONF_MISTRAL_MODEL, default=DEFAULT_MISTRAL_MODEL): vol.In(MISTRAL_MODELS),
        vol.Optional(CONF_NOTIFY_SERVICE, default=""): str,
        vol.Optional(CONF_AUTO_BACKUP_CRITICAL, default=DEFAULT_AUTO_BACKUP_CRITICAL): bool,
    }
)


def validate_user_input(user_input: dict[str, Any]) -> dict[str, str]:
    """Validate config flow input and return field errors."""
    errors: dict[str, str] = {}

    api_key = str(user_input.get(CONF_MISTRAL_API_KEY, "")).strip()
    if not api_key:
        errors[CONF_MISTRAL_API_KEY] = "invalid_api_key"

    model = str(user_input.get(CONF_MISTRAL_MODEL, DEFAULT_MISTRAL_MODEL))
    if model not in MISTRAL_MODELS:
        errors[CONF_MISTRAL_MODEL] = "invalid_model"

    notify_service = str(user_input.get(CONF_NOTIFY_SERVICE, "")).strip()
    if notify_service and (" " in notify_service or not notify_service.startswith("notify.")):
        errors[CONF_NOTIFY_SERVICE] = "invalid_notify_service"

    return errors


class HAUpdateGuardianConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for HA Update Guardian."""

    VERSION = 1

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle the initial configuration step."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        errors: dict[str, str] = {}
        if user_input is not None:
            errors = validate_user_input(user_input)
            if not errors:
                cleaned = {
                    CONF_MISTRAL_API_KEY: user_input[CONF_MISTRAL_API_KEY].strip(),
                    CONF_MISTRAL_MODEL: user_input.get(CONF_MISTRAL_MODEL, DEFAULT_MISTRAL_MODEL),
                    CONF_NOTIFY_SERVICE: user_input.get(CONF_NOTIFY_SERVICE, "").strip(),
                    CONF_AUTO_BACKUP_CRITICAL: bool(
                        user_input.get(CONF_AUTO_BACKUP_CRITICAL, DEFAULT_AUTO_BACKUP_CRITICAL)
                    ),
                }
                return self.async_create_entry(title="HA Update Guardian", data=cleaned)

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )
