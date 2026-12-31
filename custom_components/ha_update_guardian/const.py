"""Constants for the HA Update Guardian integration."""

from typing import Final

DOMAIN: Final = "ha_update_guardian"

CONF_MISTRAL_API_KEY: Final = "mistral_api_key"
CONF_MISTRAL_MODEL: Final = "mistral_model"
CONF_NOTIFY_SERVICE: Final = "notify_service"
CONF_AUTO_BACKUP_CRITICAL: Final = "auto_backup_critical"
CONF_SOAK_DAYS: Final = "soak_days"
CONF_DIGEST_MODE: Final = "digest_mode"
CONF_DIGEST_WEEKDAY: Final = "digest_weekday"

DEFAULT_MISTRAL_MODEL: Final = "mistral-small-latest"
DEFAULT_AUTO_BACKUP_CRITICAL: Final = True
DEFAULT_SOAK_DAYS: Final = 3
MIN_SOAK_DAYS: Final = 0
MAX_SOAK_DAYS: Final = 30
DEFAULT_DIGEST_MODE: Final = "weekly"
DEFAULT_DIGEST_WEEKDAY: Final = 6  # Sunday (0=Monday .. 6=Sunday)

DIGEST_MODES: Final[tuple[str, ...]] = (
    "weekly",
    "daily",
    "immediate",
)

MISTRAL_MODELS: Final[tuple[str, ...]] = (
    "mistral-small-latest",
    "mistral-medium-latest",
    "mistral-large-latest",
)
