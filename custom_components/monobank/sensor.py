"""Sensor platform for the Monobank integration."""

from __future__ import annotations

from typing import Any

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
from .const import CONF_ENABLED_ACCOUNTS, DOMAIN, MANUFACTURER
from .coordinator import MonobankCoordinator
from .util import account_label, currency_alpha, minor_to_major, own_funds_minor


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MonobankConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Balance, Own funds and Credit limit sensors per Account.

    Accounts hidden via the options-flow account picker get no entities. An
    unset or empty ``CONF_ENABLED_ACCOUNTS`` option means "all enabled", so a
    freshly added integration exposes every account by default.
    """
    coordinator = entry.runtime_data
    enabled = entry.options.get(CONF_ENABLED_ACCOUNTS)
    entities: list[MonobankAccountSensor] = []
    for account in coordinator.data.accounts:
        if enabled and account.id not in enabled:
            continue
        entities.append(MonobankBalanceSensor(coordinator, account.id))
        entities.append(MonobankOwnFundsSensor(coordinator, account.id))
        entities.append(MonobankCreditLimitSensor(coordinator, account.id))
    async_add_entities(entities)


class MonobankAccountSensor(CoordinatorEntity[MonobankCoordinator], SensorEntity):
    """Base for a monetary sensor attached to a Monobank Account device."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 2
    _unique_id_suffix = ""

    def __init__(self, coordinator: MonobankCoordinator, account_id: str) -> None:
        super().__init__(coordinator)
        self._account_id = account_id
        self._attr_unique_id = (
            f"{coordinator.data.client_id}_{account_id}_{self._unique_id_suffix}"
        )
        account = self._account
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, account_id)},
            manufacturer=MANUFACTURER,
            name=self._device_name(account),
            model=account.type.title() if account else None,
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
        return account_label(account.type, account.masked_pans)

    @property
    def native_unit_of_measurement(self) -> str | None:
        account = self._account
        if account is None:
            return None
        return currency_alpha(account.currency_code)

    @property
    def available(self) -> bool:
        return super().available and self._account is not None


class MonobankBalanceSensor(MonobankAccountSensor):
    """The spendable Balance of a Monobank Account."""

    _attr_translation_key = "balance"
    _unique_id_suffix = "balance"

    @property
    def native_value(self) -> float | None:
        account = self._account
        if account is None:
            return None
        return minor_to_major(account.balance)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Expose descriptive Account metadata as state attributes.

        These make the card identifiable and templatable without extra sensor
        entities: the account ``type``, its ``cashback_type``, the ``iban``, and
        the list of ``masked_pan`` values (an Account may back several cards).
        """
        account = self._account
        if account is None:
            return None
        return {
            "type": account.type,
            "cashback_type": account.cashback_type,
            "iban": account.iban,
            "masked_pan": account.masked_pans,
        }


class MonobankOwnFundsSensor(MonobankAccountSensor):
    """The Own funds (balance minus credit limit) of a Monobank Account.

    Reads negative when credit is in use; equals the Balance for a non-credit
    account. Never clamped at zero.
    """

    _attr_translation_key = "own_funds"
    _unique_id_suffix = "own_funds"

    @property
    def native_value(self) -> float | None:
        account = self._account
        if account is None:
            return None
        return minor_to_major(own_funds_minor(account.balance, account.credit_limit))


class MonobankCreditLimitSensor(MonobankAccountSensor):
    """The Credit limit granted on a Monobank Account."""

    _attr_translation_key = "credit_limit"
    _unique_id_suffix = "credit_limit"

    @property
    def native_value(self) -> float | None:
        account = self._account
        if account is None:
            return None
        return minor_to_major(account.credit_limit)
