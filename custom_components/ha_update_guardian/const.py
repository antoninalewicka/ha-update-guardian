"""Constants for the HA Update Guardian integration."""

from typing import Final

DOMAIN: Final = "ha_update_guardian"

CONF_MISTRAL_API_KEY: Final = "mistral_api_key"
CONF_MISTRAL_MODEL: Final = "mistral_model"
CONF_NOTIFY_SERVICE: Final = "notify_service"
CONF_AUTO_BACKUP_CRITICAL: Final = "auto_backup_critical"

DEFAULT_MISTRAL_MODEL: Final = "mistral-small-latest"
DEFAULT_AUTO_BACKUP_CRITICAL: Final = True

MISTRAL_MODELS: Final[tuple[str, ...]] = (
    "mistral-small-latest",
    "mistral-medium-latest",
    "mistral-large-latest",
)
