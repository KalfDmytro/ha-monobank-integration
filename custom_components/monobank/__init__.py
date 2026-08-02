"""The Monobank integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_TOKEN, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import MonobankApiClient
from .coordinator import MonobankCoordinator

PLATFORMS: list[Platform] = [Platform.BUTTON, Platform.SENSOR]

type MonobankConfigEntry = ConfigEntry[MonobankCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: MonobankConfigEntry) -> bool:
    """Set up Monobank from a config entry."""
    client = MonobankApiClient(async_get_clientsession(hass), entry.data[CONF_TOKEN])
    coordinator = MonobankCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: MonobankConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(
    hass: HomeAssistant, entry: MonobankConfigEntry
) -> None:
    """Reload the entry when its options change.

    A reload rebuilds the coordinator with the new poll interval and re-runs
    platform setup, so account entities are added or removed to match the
    updated account picker.
    """
    await hass.config_entries.async_reload(entry.entry_id)
