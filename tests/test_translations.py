"""strings.json and translations/en.json stay in sync, and every exception the
code raises with a translation key has a message."""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

COMPONENT = Path(__file__).resolve().parent.parent / "custom_components" / "irrigation_manager"


def _load(name: str) -> dict[str, Any]:
    return json.loads((COMPONENT / name).read_text(encoding="utf-8"))


def test_english_translation_matches_strings() -> None:
    assert _load("translations/en.json") == _load("strings.json")


def test_every_raised_exception_key_is_translated() -> None:
    exceptions = _load("strings.json")["exceptions"]
    used: set[str] = set()
    for path in COMPONENT.glob("*.py"):
        source = path.read_text(encoding="utf-8")
        used.update(re.findall(r'translation_key="([a-z_]+)"', source))
        used.update(re.findall(r'self\._error\(\s*"([a-z_]+)"', source))
    assert used
    assert sorted(used - set(exceptions)) == []
