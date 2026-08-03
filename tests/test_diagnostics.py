"""Diagnostics tests: sensitive fields must be redacted from the dump."""

from __future__ import annotations

import json
from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from homeassistant.const import CONF_TOKEN
from homeassistant.core import HomeAssistant

from custom_components.monobank.const import (
    API_BASE_URL,
    CLIENT_INFO_PATH,
    DOMAIN,
)
from custom_components.monobank.diagnostics import (
    async_get_config_entry_diagnostics,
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


async def test_diagnostics_redacts_sensitive_fields(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    client_info_payload: dict[str, Any],
) -> None:
    """Token, clientId, every masked PAN, and every IBAN must be redacted."""
    entry = await _setup(hass, aioclient_mock, client_info_payload)

    diag = await async_get_config_entry_diagnostics(hass, entry)
    blob = json.dumps(diag, ensure_ascii=False)

    # The token, the client id, and each card/IBAN from the fixture must not
    # leak in any representation (dataclass-derived fields or the raw payload).
    assert "valid-token" not in blob
    assert "abc123" not in blob
    assert "537541******1234" not in blob
    assert "537541******5678" not in blob
    assert "UA000000000000000000000000001" not in blob
    assert "UA000000000000000000000000002" not in blob

    # Redaction actually happened (placeholder present) and structure is intact.
    assert "REDACTED" in blob
    assert set(diag) == {"entry", "client_info"}
    # Non-sensitive data is still there to be useful.
    assert diag["client_info"]["accounts"][0]["balance"] == 2300000
