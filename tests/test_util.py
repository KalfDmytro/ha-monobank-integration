"""Unit tests for the pure helpers (secondary test seam — no Home Assistant)."""

from __future__ import annotations

import pytest

from custom_components.monobank.util import (
    currency_alpha,
    minor_to_major,
    own_funds_minor,
)


@pytest.mark.parametrize(
    ("minor", "expected"),
    [
        (2300000, 23000.00),
        (15000, 150.00),
        (0, 0.00),
        (-500, -5.00),  # own funds can be negative when credit is in use
        (1, 0.01),
    ],
)
def test_minor_to_major(minor: int, expected: float) -> None:
    assert minor_to_major(minor) == expected


@pytest.mark.parametrize(
    ("balance", "credit_limit", "expected"),
    [
        (2300000, 2000000, 300000),  # normal: some own funds, some credit
        (15000, 0, 15000),  # zero-credit account: own funds equals balance
        (2000000, 2300000, -300000),  # credit in use: own funds goes negative
        (0, 0, 0),
    ],
)
def test_own_funds_minor(balance: int, credit_limit: int, expected: int) -> None:
    assert own_funds_minor(balance, credit_limit) == expected


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (980, "UAH"),
        (840, "USD"),
        (978, "EUR"),
        (999, "999"),  # unknown code falls back to its numeric string
    ],
)
def test_currency_alpha(code: int, expected: str) -> None:
    assert currency_alpha(code) == expected
