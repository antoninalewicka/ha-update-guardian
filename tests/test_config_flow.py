"""Tests for HA Update Guardian config flow and entry setup."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from custom_components.ha_update_guardian import async_setup_entry, async_unload_entry
from custom_components.ha_update_guardian.config_flow import (
    HAUpdateGuardianConfigFlow,
    validate_user_input,
)
from custom_components.ha_update_guardian.const import (
    CONF_AUTO_BACKUP_CRITICAL,
    CONF_DIGEST_MODE,
    CONF_DIGEST_WEEKDAY,
    CONF_MISTRAL_API_KEY,
    CONF_MISTRAL_MODEL,
    CONF_NOTIFY_SERVICE,
    CONF_SOAK_DAYS,
    DEFAULT_DIGEST_MODE,
    DEFAULT_DIGEST_WEEKDAY,
    DEFAULT_MISTRAL_MODEL,
    DEFAULT_SOAK_DAYS,
    DOMAIN,
)


def test_validate_user_input_accepts_valid_payload() -> None:
    """Valid Mistral key, model, and notify service pass validation."""
    errors = validate_user_input(
        {
            CONF_MISTRAL_API_KEY: "msk-valid-key",
            CONF_MISTRAL_MODEL: DEFAULT_MISTRAL_MODEL,
            CONF_NOTIFY_SERVICE: "notify.mobile_app_phone",
            CONF_AUTO_BACKUP_CRITICAL: True,
        }
    )
    assert errors == {}


@pytest.mark.parametrize(
    ("payload", "expected_field", "expected_error"),
    [
        ({CONF_MISTRAL_API_KEY: "   "}, CONF_MISTRAL_API_KEY, "invalid_api_key"),
        (
            {CONF_MISTRAL_API_KEY: "msk-ok", CONF_MISTRAL_MODEL: "unknown-model"},
            CONF_MISTRAL_MODEL,
            "invalid_model",
        ),
        (
            {CONF_MISTRAL_API_KEY: "msk-ok", CONF_NOTIFY_SERVICE: "mobile_app_phone"},
            CONF_NOTIFY_SERVICE,
            "invalid_notify_service",
        ),
        (
            {CONF_MISTRAL_API_KEY: "msk-ok", CONF_NOTIFY_SERVICE: "notify.my phone"},
            CONF_NOTIFY_SERVICE,
            "invalid_notify_service",
        ),
        (
            {CONF_MISTRAL_API_KEY: "msk-ok", CONF_SOAK_DAYS: -1},
            CONF_SOAK_DAYS,
            "invalid_soak_days",
        ),
        (
            {CONF_MISTRAL_API_KEY: "msk-ok", CONF_DIGEST_MODE: "monthly"},
            CONF_DIGEST_MODE,
            "invalid_digest_mode",
        ),
        (
            {CONF_MISTRAL_API_KEY: "msk-ok", CONF_DIGEST_WEEKDAY: 7},
            CONF_DIGEST_WEEKDAY,
            "invalid_digest_weekday",
        ),
    ],
)
def test_validate_user_input_rejects_invalid_fields(
    payload: dict[str, object],
    expected_field: str,
    expected_error: str,
) -> None:
    """Invalid API key, model, or notify service produce expected error keys."""
    errors = validate_user_input(payload)
    assert errors[expected_field] == expected_error


async def test_config_flow_shows_form_then_creates_entry() -> None:
    """Config flow renders the form initially and creates a cleaned entry on submit."""
    flow = HAUpdateGuardianConfigFlow()

    form = await flow.async_step_user(None)
    assert form["type"] == "form"
    assert form["step_id"] == "user"
    assert form["errors"] == {}

    result = await flow.async_step_user(
        {
            CONF_MISTRAL_API_KEY: "  msk-secret  ",
            CONF_MISTRAL_MODEL: DEFAULT_MISTRAL_MODEL,
            CONF_NOTIFY_SERVICE: "  notify.mobile_app_phone  ",
            CONF_AUTO_BACKUP_CRITICAL: False,
        }
    )
    assert result["type"] == "create_entry"
    assert result["data"] == {
        CONF_MISTRAL_API_KEY: "msk-secret",
        CONF_MISTRAL_MODEL: DEFAULT_MISTRAL_MODEL,
        CONF_NOTIFY_SERVICE: "notify.mobile_app_phone",
        CONF_AUTO_BACKUP_CRITICAL: False,
        CONF_SOAK_DAYS: DEFAULT_SOAK_DAYS,
        CONF_DIGEST_MODE: DEFAULT_DIGEST_MODE,
        CONF_DIGEST_WEEKDAY: DEFAULT_DIGEST_WEEKDAY,
    }


async def test_config_flow_aborts_when_already_configured() -> None:
    """Second configuration attempt aborts because only one instance is allowed."""
    flow = HAUpdateGuardianConfigFlow()
    flow._configured_ids.add(DOMAIN)

    with pytest.raises(Exception, match="already_configured"):
        await flow.async_step_user(None)


async def test_setup_and_unload_entry() -> None:
    """Entry setup stores config data and unload removes it."""
    hass = SimpleNamespace(data={})
    entry = SimpleNamespace(entry_id="entry-1", data={CONF_MISTRAL_API_KEY: "msk-test"})

    assert await async_setup_entry(hass, entry) is True  # type: ignore[arg-type]
    assert hass.data[DOMAIN]["entry-1"] == {CONF_MISTRAL_API_KEY: "msk-test"}

    assert await async_unload_entry(hass, entry) is True  # type: ignore[arg-type]
    assert "entry-1" not in hass.data[DOMAIN]
