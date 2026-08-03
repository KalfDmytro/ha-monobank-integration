"""Localization tests: strings and every translation share one key structure."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

COMPONENT = Path("custom_components/monobank")


def _key_paths(obj: Any, prefix: str = "") -> set[str]:
    """Return the set of nested key paths in a JSON object."""
    paths: set[str] = set()
    if isinstance(obj, dict):
        for key, value in obj.items():
            path = f"{prefix}/{key}"
            paths.add(path)
            paths |= _key_paths(value, path)
    return paths


def _load(name: str) -> dict[str, Any]:
    return json.loads((COMPONENT / name).read_text(encoding="utf-8"))


def test_en_translation_matches_strings() -> None:
    """translations/en.json mirrors strings.json exactly."""
    assert _key_paths(_load("strings.json")) == _key_paths(
        _load("translations/en.json")
    )


def test_uk_translation_matches_strings() -> None:
    """translations/uk.json has the same keys as strings.json (values differ)."""
    assert _key_paths(_load("strings.json")) == _key_paths(
        _load("translations/uk.json")
    )
