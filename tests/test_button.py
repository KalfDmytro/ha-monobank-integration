"""Button tests: coalescing behaviour and error-resilient refreshes."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from homeassistant.const import CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.monobank.const import (
    API_BASE_URL,
    CLIENT_INFO_PATH,
    DOMAIN,
)

CLIENT_INFO_URL = f"{API_BASE_URL}{CLIENT_INFO_PATH}"
UAH_UNIQUE_ID = "abc123_acc-uah_balance"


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


async def test_one_refresh_button_per_entry(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """Exactly one Refresh button is created per config entry."""
    entry = await _setup(hass, aioclient_mock, client_info_payload)

    ent_reg = er.async_get(hass)
    buttons = [
        e
        for e in er.async_entries_for_config_entry(ent_reg, entry.entry_id)
        if e.domain == "button"
    ]
    assert len(buttons) == 1
    assert buttons[0].unique_id == "abc123_refresh"


async def test_refresh_within_window_serves_cache(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """A press within 60s of the last success makes no second HTTP call."""
    entry = await _setup(hass, aioclient_mock, client_info_payload)
    coordinator = entry.runtime_data

    # The initial first refresh happened during setup and is recent.
    assert aioclient_mock.call_count == 1

    await coordinator.async_manual_refresh()
    await hass.async_block_till_done()

    # Coalesced: still just the one call from setup.
    assert aioclient_mock.call_count == 1


async def test_rapid_double_refresh_is_one_http_call(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """Two back-to-back manual refreshes yield exactly one fetch."""
    entry = await _setup(hass, aioclient_mock, client_info_payload)
    coordinator = entry.runtime_data
    assert aioclient_mock.call_count == 1

    # Push the last success outside the 60s window so a real fetch fires.
    coordinator._last_success = dt_util.utcnow() - timedelta(seconds=120)

    await coordinator.async_manual_refresh()
    await coordinator.async_manual_refresh()
    await hass.async_block_till_done()

    # First press fetched (call 2); the second landed within 60s and coalesced.
    assert aioclient_mock.call_count == 2


async def test_button_press_triggers_real_fetch(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """Pressing the button >60s after success updates all accounts."""
    entry = await _setup(hass, aioclient_mock, client_info_payload)
    coordinator = entry.runtime_data
    ent_reg = er.async_get(hass)

    button_id = ent_reg.async_get_entity_id("button", DOMAIN, "abc123_refresh")
    assert button_id

    coordinator._last_success = dt_util.utcnow() - timedelta(seconds=120)
    calls_before = aioclient_mock.call_count

    await hass.services.async_call(
        "button", "press", {"entity_id": button_id}, blocking=True
    )
    await hass.async_block_till_done()

    assert aioclient_mock.call_count == calls_before + 1


async def test_failed_refresh_retains_values(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """A 429 on refresh keeps last-known sensor values (no unavailable flip)."""
    entry = await _setup(hass, aioclient_mock, client_info_payload)
    coordinator = entry.runtime_data
    ent_reg = er.async_get(hass)

    uah_id = ent_reg.async_get_entity_id("sensor", DOMAIN, UAH_UNIQUE_ID)
    assert uah_id
    assert float(hass.states.get(uah_id).state) == 23000.00

    # The next fetch will be rate-limited.
    aioclient_mock.clear_requests()
    aioclient_mock.get(CLIENT_INFO_URL, status=429)

    coordinator._last_success = dt_util.utcnow() - timedelta(seconds=120)
    await coordinator.async_manual_refresh()
    await hass.async_block_till_done()

    # The coordinator kept serving cached data, so entities stay available.
    assert coordinator.last_update_success is True
    state = hass.states.get(uah_id)
    assert state.state != "unavailable"
    assert float(state.state) == 23000.00
