"""Config flow for the HA Update Guardian integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import (
    CONF_AUTO_BACKUP_CRITICAL,
    CONF_DIGEST_MODE,
    CONF_DIGEST_WEEKDAY,
    CONF_MISTRAL_API_KEY,
    CONF_MISTRAL_MODEL,
    CONF_NOTIFY_SERVICE,
    CONF_SOAK_DAYS,
    DEFAULT_AUTO_BACKUP_CRITICAL,
    DEFAULT_DIGEST_MODE,
    DEFAULT_DIGEST_WEEKDAY,
    DEFAULT_MISTRAL_MODEL,
    DEFAULT_SOAK_DAYS,
    DIGEST_MODES,
    DOMAIN,
    MAX_SOAK_DAYS,
    MIN_SOAK_DAYS,
    MISTRAL_MODELS,
)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_MISTRAL_API_KEY): str,
        vol.Optional(CONF_MISTRAL_MODEL, default=DEFAULT_MISTRAL_MODEL): vol.In(MISTRAL_MODELS),
        vol.Optional(CONF_NOTIFY_SERVICE, default=""): str,
        vol.Optional(CONF_AUTO_BACKUP_CRITICAL, default=DEFAULT_AUTO_BACKUP_CRITICAL): bool,
        vol.Optional(CONF_SOAK_DAYS, default=DEFAULT_SOAK_DAYS): vol.All(
            vol.Coerce(int), vol.Range(min=MIN_SOAK_DAYS, max=MAX_SOAK_DAYS)
        ),
        vol.Optional(CONF_DIGEST_MODE, default=DEFAULT_DIGEST_MODE): vol.In(DIGEST_MODES),
        vol.Optional(CONF_DIGEST_WEEKDAY, default=DEFAULT_DIGEST_WEEKDAY): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=6)
        ),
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

    soak_days = user_input.get(CONF_SOAK_DAYS, DEFAULT_SOAK_DAYS)
    if (
        isinstance(soak_days, bool)
        or not isinstance(soak_days, int)
        or not (MIN_SOAK_DAYS <= soak_days <= MAX_SOAK_DAYS)
    ):
        errors[CONF_SOAK_DAYS] = "invalid_soak_days"

    digest_mode = str(user_input.get(CONF_DIGEST_MODE, DEFAULT_DIGEST_MODE))
    if digest_mode not in DIGEST_MODES:
        errors[CONF_DIGEST_MODE] = "invalid_digest_mode"

    digest_weekday = user_input.get(CONF_DIGEST_WEEKDAY, DEFAULT_DIGEST_WEEKDAY)
    if (
        isinstance(digest_weekday, bool)
        or not isinstance(digest_weekday, int)
        or not (0 <= digest_weekday <= 6)
    ):
        errors[CONF_DIGEST_WEEKDAY] = "invalid_digest_weekday"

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
                    CONF_SOAK_DAYS: int(user_input.get(CONF_SOAK_DAYS, DEFAULT_SOAK_DAYS)),
                    CONF_DIGEST_MODE: str(user_input.get(CONF_DIGEST_MODE, DEFAULT_DIGEST_MODE)),
                    CONF_DIGEST_WEEKDAY: int(
                        user_input.get(CONF_DIGEST_WEEKDAY, DEFAULT_DIGEST_WEEKDAY)
                    ),
                }
                return self.async_create_entry(title="HA Update Guardian", data=cleaned)

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )
