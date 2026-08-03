"""DataUpdateCoordinator for the Monobank integration."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    ClientInfo,
    MonobankApiClient,
    MonobankApiError,
    MonobankAuthError,
)
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL_SECONDS,
    DOMAIN,
    MIN_SCAN_INTERVAL_SECONDS,
)

_LOGGER = logging.getLogger(__name__)


def _resolve_update_interval(entry: ConfigEntry) -> timedelta:
    """Return the configured poll interval, floored at the rate-limit minimum.

    Reads ``CONF_SCAN_INTERVAL`` from the entry options (falling back to the
    3600s default) and clamps it to at least ``MIN_SCAN_INTERVAL_SECONDS`` so a
    user can never configure an interval Monobank would rate-limit.
    """
    seconds = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_SECONDS)
    seconds = max(int(seconds), MIN_SCAN_INTERVAL_SECONDS)
    return timedelta(seconds=seconds)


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
            update_interval=_resolve_update_interval(entry),
            config_entry=entry,
        )
        self.client = client
        # Timestamp of the last SUCCESSFUL fetch, used to coalesce manual
        # refreshes inside Monobank's 60-second rate-limit window.
        self._last_success: datetime | None = None

    async def _async_update_data(self) -> ClientInfo:
        """Fetch the latest client info, translating API errors for HA.

        Rate-limit and network errors are treated as transient: if we already
        hold data we keep serving it (so sensors retain their last known values
        instead of flipping to unavailable on a single blip). A rejected token
        means it was revoked in the Monobank app, so we raise the reauth
        condition to prompt the user for a fresh one.
        """
        try:
            data = await self.client.async_get_client_info()
        except MonobankAuthError as err:
            # A revoked token can only be replaced by the user; raising this
            # starts Home Assistant's reauth flow against the existing entry.
            raise ConfigEntryAuthFailed(f"Monobank token rejected: {err}") from err
        except MonobankApiError as err:
            # Covers rate-limit (429) and network/timeout errors alike.
            if self.data is not None:
                _LOGGER.debug(
                    "Transient Monobank error, keeping last known data: %s", err
                )
                return self.data
            raise UpdateFailed(f"Error talking to Monobank: {err}") from err

        self._last_success = dt_util.utcnow()
        return data

    async def async_manual_refresh(self) -> None:
        """Refresh on demand, coalescing calls within the rate-limit window.

        A manual refresh landing within ``MIN_SCAN_INTERVAL_SECONDS`` of the
        last successful fetch serves the already-current cached data instead of
        firing a request that Monobank would reject with HTTP 429. The button is
        therefore always responsive and can never cause a rate-limit error.
        """
        if self._last_success is not None:
            elapsed = (dt_util.utcnow() - self._last_success).total_seconds()
            if elapsed < MIN_SCAN_INTERVAL_SECONDS:
                _LOGGER.debug(
                    "Coalescing manual refresh: %.0fs since last success", elapsed
                )
                return

        await self.async_refresh()
