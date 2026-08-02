"""Config-flow tests, driven from a canned /client-info response."""

from __future__ import annotations

from typing import Any

from copy import deepcopy

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_USER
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


async def _setup_entry(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    payload: dict[str, Any],
) -> MockConfigEntry:
    """Set up a configured entry from a canned client-info payload."""
    aioclient_mock.get(CLIENT_INFO_URL, json=payload)
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="abc123", data={CONF_TOKEN: "old-token"}
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_auth_error_during_update_triggers_reauth(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """A 403 on a routine update starts a reauth flow for the entry."""
    entry = await _setup_entry(hass, aioclient_mock, client_info_payload)

    # The token is revoked in the Monobank app: subsequent polls now 403.
    aioclient_mock.clear_requests()
    aioclient_mock.get(CLIENT_INFO_URL, status=403)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    flows = hass.config_entries.flow.async_progress()
    reauth_flows = [f for f in flows if f["context"]["source"] == SOURCE_REAUTH]
    assert len(reauth_flows) == 1
    assert reauth_flows[0]["context"]["entry_id"] == entry.entry_id


async def test_reauth_success_updates_token_in_place(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """A valid same-profile token updates the entry and resumes updates."""
    entry = await _setup_entry(hass, aioclient_mock, client_info_payload)

    result = await entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: "fresh-token"}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    # The token is replaced in place; the profile identity is unchanged.
    assert entry.data[CONF_TOKEN] == "fresh-token"
    assert entry.unique_id == "abc123"


async def test_reauth_wrong_account_rejected(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """A token for a different profile (clientId) is refused."""
    entry = await _setup_entry(hass, aioclient_mock, client_info_payload)

    # The reauth validation call returns a DIFFERENT profile's clientId.
    other_payload = deepcopy(client_info_payload)
    other_payload["clientId"] = "other999"
    aioclient_mock.clear_requests()
    aioclient_mock.get(CLIENT_INFO_URL, json=other_payload)

    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: "someone-elses-token"}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "wrong_account"}
    # The entry is untouched.
    assert entry.data[CONF_TOKEN] == "old-token"
    assert entry.unique_id == "abc123"
