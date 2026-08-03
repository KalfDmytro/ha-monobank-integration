"""Diagnostics support for the Monobank integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import MonobankConfigEntry
from .api import Account, ClientInfo

# Fields that identify the profile, its cards, or grant access, redacted from
# every diagnostics download. Covers both the camelCase keys in the raw
# ``/client-info`` payload and the snake_case dataclass-derived fields so the
# redaction holds whichever representation is serialised.
TO_REDACT = {
    "token",
    "clientId",
    "client_id",
    "maskedPan",
    "masked_pans",
    "iban",
    "sendId",
    "send_id",
}


def _account_dict(account: Account) -> dict[str, Any]:
    """Serialise an Account's dataclass-derived fields for diagnostics."""
    return {
        "id": account.id,
        "send_id": account.send_id,
        "balance": account.balance,
        "credit_limit": account.credit_limit,
        "type": account.type,
        "currency_code": account.currency_code,
        "cashback_type": account.cashback_type,
        "masked_pans": account.masked_pans,
        "iban": account.iban,
    }


def _client_info_dict(client_info: ClientInfo) -> dict[str, Any]:
    """Serialise the coordinator's ClientInfo, raw payload included."""
    return {
        "client_id": client_info.client_id,
        "name": client_info.name,
        "accounts": [_account_dict(account) for account in client_info.accounts],
        "raw": client_info.raw,
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: MonobankConfigEntry
) -> dict[str, Any]:
    """Return redacted diagnostics for a Monobank config entry.

    Dumps the config entry (data and options) and the coordinator's fetched
    client info -- both the dataclass-derived fields and the raw ``/client-info``
    payload -- with the token, client id, masked PANs, IBANs, and transfer send
    ids removed via :func:`async_redact_data`.
    """
    coordinator = entry.runtime_data
    return {
        "entry": {
            "data": async_redact_data(entry.data, TO_REDACT),
            "options": async_redact_data(entry.options, TO_REDACT),
        },
        "client_info": async_redact_data(
            _client_info_dict(coordinator.data), TO_REDACT
        ),
    }
