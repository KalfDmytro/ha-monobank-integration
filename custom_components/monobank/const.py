"""Constants for the Monobank integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "monobank"
MANUFACTURER: Final = "monobank"

API_BASE_URL: Final = "https://api.monobank.ua"
CLIENT_INFO_PATH: Final = "/personal/client-info"

# Monobank rate-limits /personal/client-info to one call per 60 seconds.
DEFAULT_SCAN_INTERVAL: Final = timedelta(hours=1)
DEFAULT_SCAN_INTERVAL_SECONDS: Final = 3600
MIN_SCAN_INTERVAL_SECONDS: Final = 60

# Options-flow keys.
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_ENABLED_ACCOUNTS: Final = "enabled_accounts"

# ISO 4217 numeric -> alpha, for the currencies Monobank accounts use.
CURRENCY_CODES: Final[dict[int, str]] = {
    980: "UAH",
    840: "USD",
    978: "EUR",
    826: "GBP",
    756: "CHF",
    985: "PLN",
    203: "CZK",
    348: "HUF",
    124: "CAD",
    36: "AUD",
}
