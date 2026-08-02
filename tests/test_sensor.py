"""Sensor tests: from a canned /client-info payload to entity states."""

from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from homeassistant.const import CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.monobank.const import (
    API_BASE_URL,
    CLIENT_INFO_PATH,
    DOMAIN,
)

CLIENT_INFO_URL = f"{API_BASE_URL}{CLIENT_INFO_PATH}"


async def _setup(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    payload: dict[str, Any],
) -> MockConfigEntry:
    aioclient_mock.get(CLIENT_INFO_URL, json=payload)
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="abc123", data={CONF_TOKEN: "valid-token"}
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_one_device_per_account(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """Each account becomes exactly one device.

    A profile-level device (keyed by client id) also exists to host the
    per-Profile Refresh button; the per-account devices are asserted here.
    """
    entry = await _setup(hass, aioclient_mock, client_info_payload)

    devices = dr.async_entries_for_config_entry(
        dr.async_get(hass), entry.entry_id
    )
    identifiers = {next(iter(d.identifiers)) for d in devices}
    account_identifiers = {i for i in identifiers if i != (DOMAIN, "abc123")}
    assert account_identifiers == {(DOMAIN, "acc-uah"), (DOMAIN, "acc-usd")}


async def test_balance_values_and_currency(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """Balances are converted from minor units and denominated per currency."""
    await _setup(hass, aioclient_mock, client_info_payload)
    ent_reg = er.async_get(hass)

    uah_id = ent_reg.async_get_entity_id("sensor", DOMAIN, "abc123_acc-uah_balance")
    usd_id = ent_reg.async_get_entity_id("sensor", DOMAIN, "abc123_acc-usd_balance")
    assert uah_id and usd_id

    uah = hass.states.get(uah_id)
    assert float(uah.state) == 23000.00
    assert uah.attributes["unit_of_measurement"] == "UAH"

    usd = hass.states.get(usd_id)
    assert float(usd.state) == 150.00
    assert usd.attributes["unit_of_measurement"] == "USD"
