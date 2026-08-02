"""Config-flow tests, driven from a canned /client-info response."""

from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.monobank.const import (
    API_BASE_URL,
    CLIENT_INFO_PATH,
    DOMAIN,
)

CLIENT_INFO_URL = f"{API_BASE_URL}{CLIENT_INFO_PATH}"


async def test_user_flow_success(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """A valid token creates an entry titled with the profile name."""
    aioclient_mock.get(CLIENT_INFO_URL, json=client_info_payload)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: "valid-token"}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Dmytro K."
    assert result["data"] == {CONF_TOKEN: "valid-token"}
    assert result["result"].unique_id == "abc123"


async def test_user_flow_invalid_auth(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A rejected token shows the invalid_auth error on the form."""
    aioclient_mock.get(CLIENT_INFO_URL, status=403)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: "bad-token"}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_flow_rate_limited(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A 429 during setup maps to the rate_limited error."""
    aioclient_mock.get(CLIENT_INFO_URL, status=429)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: "any-token"}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "rate_limited"}


async def test_user_flow_duplicate_aborts(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """Re-adding the same profile (clientId) aborts as already_configured."""
    existing = MockConfigEntry(
        domain=DOMAIN, unique_id="abc123", data={CONF_TOKEN: "old"}
    )
    existing.add_to_hass(hass)
    aioclient_mock.get(CLIENT_INFO_URL, json=client_info_payload)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: "new-token"}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
