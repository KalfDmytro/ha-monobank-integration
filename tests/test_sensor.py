"""Sensor tests: from a canned /client-info payload to entity states."""

from __future__ import annotations

import copy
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
    CONF_ENABLED_ACCOUNTS,
    DOMAIN,
)

CLIENT_INFO_URL = f"{API_BASE_URL}{CLIENT_INFO_PATH}"


async def _setup(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    payload: dict[str, Any],
    options: dict[str, Any] | None = None,
) -> MockConfigEntry:
    aioclient_mock.get(CLIENT_INFO_URL, json=payload)
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="abc123",
        data={CONF_TOKEN: "valid-token"},
        options=options or {},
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


async def test_own_funds_values_and_currency(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """Own funds is balance minus credit limit, in the account currency."""
    await _setup(hass, aioclient_mock, client_info_payload)
    ent_reg = er.async_get(hass)

    uah_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "abc123_acc-uah_own_funds"
    )
    usd_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "abc123_acc-usd_own_funds"
    )
    assert uah_id and usd_id

    # 2300000 - 2000000 = 300000 minor units -> 3000.00 UAH
    uah = hass.states.get(uah_id)
    assert float(uah.state) == 3000.00
    assert uah.attributes["unit_of_measurement"] == "UAH"

    # 15000 - 0 = 15000 minor units -> 150.00 USD (equals balance, no credit)
    usd = hass.states.get(usd_id)
    assert float(usd.state) == 150.00
    assert usd.attributes["unit_of_measurement"] == "USD"


async def test_credit_limit_values_and_currency(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """Each account exposes its credit limit, in the account currency."""
    await _setup(hass, aioclient_mock, client_info_payload)
    ent_reg = er.async_get(hass)

    uah_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "abc123_acc-uah_credit_limit"
    )
    usd_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "abc123_acc-usd_credit_limit"
    )
    assert uah_id and usd_id

    uah = hass.states.get(uah_id)
    assert float(uah.state) == 20000.00
    assert uah.attributes["unit_of_measurement"] == "UAH"

    usd = hass.states.get(usd_id)
    assert float(usd.state) == 0.00
    assert usd.attributes["unit_of_measurement"] == "USD"


async def test_balance_exposes_account_metadata_attributes(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """The Balance sensor carries descriptive Account metadata as attributes."""
    await _setup(hass, aioclient_mock, client_info_payload)
    ent_reg = er.async_get(hass)

    uah_id = ent_reg.async_get_entity_id("sensor", DOMAIN, "abc123_acc-uah_balance")
    assert uah_id

    uah = hass.states.get(uah_id)
    assert uah.attributes["type"] == "black"
    assert uah.attributes["cashback_type"] == "UAH"
    assert uah.attributes["iban"] == "UA000000000000000000000000001"
    assert uah.attributes["masked_pan"] == ["537541******1234"]


async def test_device_name_reflects_type_and_masked_card(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """The Account device is labelled by its type and primary masked card."""
    entry = await _setup(hass, aioclient_mock, client_info_payload)
    dev_reg = dr.async_get(hass)

    device = dev_reg.async_get_device(identifiers={(DOMAIN, "acc-uah")})
    assert device is not None
    assert device.name == "Black · 537541******1234"
    assert device.model == "Black"


async def test_own_funds_reads_negative_when_credit_in_use(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """Own funds is not clamped: it goes negative when credit is spent."""
    # Copy the fixture and drive the UAH account into its credit line
    # (creditLimit > balance) without mutating the shared fixture.
    payload = copy.deepcopy(client_info_payload)
    payload["accounts"][0]["balance"] = 500000
    payload["accounts"][0]["creditLimit"] = 2000000

    await _setup(hass, aioclient_mock, payload)
    ent_reg = er.async_get(hass)

    uah_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "abc123_acc-uah_own_funds"
    )
    assert uah_id

    # 500000 - 2000000 = -1500000 minor units -> -15000.00 UAH
    uah = hass.states.get(uah_id)
    assert float(uah.state) == -15000.00
    assert uah.attributes["unit_of_measurement"] == "UAH"


async def test_hidden_account_has_no_entities_or_device(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """An account excluded by the picker produces no entities and no device."""
    entry = await _setup(
        hass,
        aioclient_mock,
        client_info_payload,
        options={CONF_ENABLED_ACCOUNTS: ["acc-uah"]},
    )
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)

    # The enabled account keeps its sensors.
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, "abc123_acc-uah_balance")

    # The hidden account has no sensors of any kind.
    for suffix in ("balance", "own_funds", "credit_limit"):
        assert (
            ent_reg.async_get_entity_id("sensor", DOMAIN, f"abc123_acc-usd_{suffix}")
            is None
        )

    # ...and no device.
    assert dev_reg.async_get_device(identifiers={(DOMAIN, "acc-usd")}) is None
    assert dev_reg.async_get_device(identifiers={(DOMAIN, "acc-uah")}) is not None
