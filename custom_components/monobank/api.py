"""Async client and data models for the Monobank personal API."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

import aiohttp

from .const import API_BASE_URL, CLIENT_INFO_PATH

REQUEST_TIMEOUT = 15


class MonobankApiError(Exception):
    """Base error for any failed Monobank API interaction."""


class MonobankAuthError(MonobankApiError):
    """The token was rejected (HTTP 401/403)."""


class MonobankRateLimitError(MonobankApiError):
    """The 60-second rate limit was exceeded (HTTP 429)."""


@dataclass(slots=True)
class Account:
    """A single Monobank Account (the unit of balance).

    An Account may back several Cards; ``masked_pans`` is therefore a list.
    ``balance`` and ``credit_limit`` are in minor units (kopiykas).
    """

    id: str
    send_id: str
    balance: int
    credit_limit: int
    type: str
    currency_code: int
    cashback_type: str
    masked_pans: list[str]
    iban: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Account:
        """Build an Account from a raw client-info account entry."""
        return cls(
            id=data["id"],
            send_id=data.get("sendId", ""),
            balance=data.get("balance", 0),
            credit_limit=data.get("creditLimit", 0),
            type=data.get("type", "unknown"),
            currency_code=data.get("currencyCode", 0),
            cashback_type=data.get("cashbackType", "None"),
            masked_pans=list(data.get("maskedPan", [])),
            iban=data.get("iban", ""),
        )


@dataclass(slots=True)
class ClientInfo:
    """The result of /personal/client-info for one Profile."""

    client_id: str
    name: str
    accounts: list[Account]
    # The full raw payload (accounts and jars) is retained so later slices can
    # add jar sensors without changing the fetch layer.
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ClientInfo:
        """Build a ClientInfo from the raw client-info response."""
        return cls(
            client_id=data.get("clientId", ""),
            name=data.get("name", ""),
            accounts=[Account.from_dict(a) for a in data.get("accounts", [])],
            raw=data,
        )


class MonobankApiClient:
    """Thin async wrapper over the Monobank personal API."""

    def __init__(self, session: aiohttp.ClientSession, token: str) -> None:
        self._session = session
        self._token = token

    async def async_get_client_info(self) -> ClientInfo:
        """Fetch client and account info.

        Raises MonobankAuthError on 401/403, MonobankRateLimitError on 429, and
        MonobankApiError on any other failure (bad status, network, timeout).
        """
        url = f"{API_BASE_URL}{CLIENT_INFO_PATH}"
        headers = {"X-Token": self._token}
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                async with self._session.get(url, headers=headers) as resp:
                    if resp.status in (401, 403):
                        raise MonobankAuthError("Token rejected by Monobank")
                    if resp.status == 429:
                        raise MonobankRateLimitError("Rate limited by Monobank")
                    if resp.status != 200:
                        raise MonobankApiError(f"Unexpected status {resp.status}")
                    data = await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise MonobankApiError(f"Failed to reach Monobank: {err}") from err

        return ClientInfo.from_dict(data)
