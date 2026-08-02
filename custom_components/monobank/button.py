"""Button platform for the Monobank integration."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import MonobankConfigEntry
from .const import DOMAIN, MANUFACTURER
from .coordinator import MonobankCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MonobankConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the single per-Profile Refresh button."""
    coordinator = entry.runtime_data
    async_add_entities([MonobankRefreshButton(coordinator)])


class MonobankRefreshButton(CoordinatorEntity[MonobankCoordinator], ButtonEntity):
    """Requests an immediate, rate-limit-safe coordinator refresh."""

    _attr_has_entity_name = True
    _attr_translation_key = "refresh"

    def __init__(self, coordinator: MonobankCoordinator) -> None:
        super().__init__(coordinator)
        client_id = coordinator.data.client_id
        self._attr_unique_id = f"{client_id}_refresh"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, client_id)},
            manufacturer=MANUFACTURER,
            name=self._device_name(coordinator),
        )

    @staticmethod
    def _device_name(coordinator: MonobankCoordinator) -> str:
        name = coordinator.data.name
        return f"Monobank {name}" if name else "Monobank profile"

    async def async_press(self) -> None:
        """Request a refresh, coalescing presses inside the 60-second window."""
        await self.coordinator.async_manual_refresh()
