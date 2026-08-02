"""Shared fixtures for the Monobank test suite."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading of the custom_components/monobank integration in tests."""
    yield


@pytest.fixture
def client_info_payload() -> dict[str, Any]:
    """The canned /personal/client-info response used at the HTTP seam."""
    path = Path(__file__).parent / "fixtures" / "client_info.json"
    return json.loads(path.read_text(encoding="utf-8"))
