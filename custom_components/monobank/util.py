"""Pure helpers for the Monobank integration.

Deliberately free of any Home Assistant imports so the money math and currency
mapping can be unit-tested in isolation (the secondary test seam).
"""

from __future__ import annotations

from .const import CURRENCY_CODES


def minor_to_major(minor_units: int) -> float:
    """Convert a Monobank amount in minor units (kopiykas) to major units.

    Monobank returns balance/creditLimit as integers in the currency's minor
    unit; dividing by 100 yields the human-readable amount. Negative values
    (e.g. own funds when credit is in use) pass through unchanged in sign.
    """
    return round(minor_units / 100, 2)


def own_funds_minor(balance: int, credit_limit: int) -> int:
    """Return an Account's own funds in minor units (kopiykas).

    Own funds is ``balance - credit_limit``: the part of the balance that is
    the customer's own money rather than borrowed credit. The result is *not*
    clamped at zero, so it reads negative when credit is in use; for a
    non-credit account (``credit_limit == 0``) it equals the balance.
    """
    return balance - credit_limit


def currency_alpha(currency_code: int) -> str:
    """Map an ISO 4217 numeric currency code to its alpha code.

    Falls back to the numeric code as a string when unknown, so an unexpected
    currency never breaks entity creation.
    """
    return CURRENCY_CODES.get(currency_code, str(currency_code))


def account_label(account_type: str, masked_pans: list[str]) -> str:
    """Build a human-recognisable label for an Account device.

    Combines the title-cased account ``type`` with its primary masked card
    (the first entry of ``masked_pans``), e.g. ``"Black · 537541******1234"``.
    Falls back to just the title-cased type when the Account has no cards, so a
    card-less account (e.g. an FOP account) still gets a readable label.
    """
    label = account_type.title()
    if masked_pans:
        label = f"{label} · {masked_pans[0]}"
    return label


def account_picker_label(
    account_type: str, currency_code: int, masked_pans: list[str]
) -> str:
    """Build a label for the options-flow Account picker.

    Extends :func:`account_label` with the currency alpha code so a user can
    tell same-type accounts apart at a glance, e.g.
    ``"Black · UAH · 537541******1234"``. A card-less account still reads as
    ``"Black · UAH"``.
    """
    label = f"{account_type.title()} · {currency_alpha(currency_code)}"
    if masked_pans:
        label = f"{label} · {masked_pans[0]}"
    return label
