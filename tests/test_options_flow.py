"""Options-flow tests: interval floor, account picker and entry reload."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from homeassistant.const import CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.monobank.const import (
    API_BASE_URL,
    CLIENT_INFO_PATH,
    CONF_ENABLED_ACCOUNTS,
    CONF_SCAN_INTERVAL,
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


def _schema_fields(result: dict[str, Any]) -> dict[str, Any]:
    """Map field name -> voluptuous marker for a shown form."""
    return {str(key): key for key in result["data_schema"].schema}


async def test_options_lists_all_accounts_default_all(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """The picker offers every account and defaults to all enabled."""
    entry = await _setup(hass, aioclient_mock, client_info_payload)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    fields = _schema_fields(result)
    enabled_key = fields[CONF_ENABLED_ACCOUNTS]
    selector = result["data_schema"].schema[enabled_key]
    offered = {opt["value"] for opt in selector.config["options"]}
    assert offered == {"acc-uah", "acc-usd"}

    # Default enables all accounts.
    assert set(enabled_key.default()) == {"acc-uah", "acc-usd"}

    # Labels carry type, currency and masked card.
    labels = {opt["value"]: opt["label"] for opt in selector.config["options"]}
    assert labels["acc-uah"] == "Black · UAH · 537541******1234"


async def test_options_rejects_sub_60_interval(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """A sub-60s interval is rejected with a form error, not stored."""
    entry = await _setup(hass, aioclient_mock, client_info_payload)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SCAN_INTERVAL: 30, CONF_ENABLED_ACCOUNTS: ["acc-uah", "acc-usd"]},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_SCAN_INTERVAL: "interval_too_low"}
    assert entry.options == {}


async def test_options_valid_interval_reloads_and_takes_effect(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """A valid interval is stored and the reloaded coordinator uses it."""
    entry = await _setup(hass, aioclient_mock, client_info_payload)
    assert entry.runtime_data.update_interval == timedelta(hours=1)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SCAN_INTERVAL: 120, CONF_ENABLED_ACCOUNTS: ["acc-uah", "acc-usd"]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    assert entry.options[CONF_SCAN_INTERVAL] == 120
    # The update listener reloaded the entry with a fresh coordinator.
    assert entry.runtime_data.update_interval == timedelta(seconds=120)
