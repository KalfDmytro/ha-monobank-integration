"""DataUpdateCoordinator for the Monobank integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    ClientInfo,
    MonobankApiClient,
    MonobankApiError,
    MonobankAuthError,
    MonobankRateLimitError,
)
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class MonobankCoordinator(DataUpdateCoordinator[ClientInfo]):
    """Polls /personal/client-info once per cycle and fans out to all Accounts."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: MonobankApiClient,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=DEFAULT_SCAN_INTERVAL,
            config_entry=entry,
        )
        self.client = client

    async def _async_update_data(self) -> ClientInfo:
        """Fetch the latest client info, translating API errors for HA."""
        try:
            return await self.client.async_get_client_info()
        except MonobankAuthError as err:
            # Reauth handling arrives in a later slice; for now surface as a
            # normal update failure rather than silently spinning.
            raise UpdateFailed(f"Monobank token rejected: {err}") from err
        except MonobankRateLimitError as err:
            raise UpdateFailed(f"Monobank rate limit hit: {err}") from err
        except MonobankApiError as err:
            raise UpdateFailed(f"Error talking to Monobank: {err}") from err
