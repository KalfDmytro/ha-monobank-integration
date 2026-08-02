"""Sensor platform for the Monobank integration."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import MonobankConfigEntry
from .api import Account
from .const import DOMAIN, MANUFACTURER
from .coordinator import MonobankCoordinator
from .util import currency_alpha, minor_to_major


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MonobankConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up one Balance sensor per Account."""
    coordinator = entry.runtime_data
    async_add_entities(
        MonobankBalanceSensor(coordinator, account.id)
        for account in coordinator.data.accounts
    )


class MonobankBalanceSensor(CoordinatorEntity[MonobankCoordinator], SensorEntity):
    """The spendable Balance of a Monobank Account."""

    _attr_has_entity_name = True
    _attr_translation_key = "balance"
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator: MonobankCoordinator, account_id: str) -> None:
        super().__init__(coordinator)
        self._account_id = account_id
        self._attr_unique_id = (
            f"{coordinator.data.client_id}_{account_id}_balance"
        )
        account = self._account
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, account_id)},
            manufacturer=MANUFACTURER,
            name=self._device_name(account),
            model=account.type if account else None,
        )

    @property
    def _account(self) -> Account | None:
        """Locate this sensor's Account in the latest coordinator data."""
        for account in self.coordinator.data.accounts:
            if account.id == self._account_id:
                return account
        return None

    @staticmethod
    def _device_name(account: Account | None) -> str:
        if account is None:
            return "Monobank account"
        return f"Monobank {account.type} {currency_alpha(account.currency_code)}"

    @property
    def native_value(self) -> float | None:
        account = self._account
        if account is None:
            return None
        return minor_to_major(account.balance)

    @property
    def native_unit_of_measurement(self) -> str | None:
        account = self._account
        if account is None:
            return None
        return currency_alpha(account.currency_code)

    @property
    def available(self) -> bool:
        return super().available and self._account is not None
