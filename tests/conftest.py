"""Test bootstrap.

The integration's package __init__ pulls in Home Assistant, which we don't want
to require just to exercise pure scheduling logic. Register a lightweight
`irrigation_manager` namespace package whose __path__ points at the real source
dir, so submodules import without executing the HA-heavy __init__.
"""
from __future__ import annotations

from pathlib import Path
import sys
import types

import pytest

_CC = Path(__file__).resolve().parent.parent / "custom_components"

if "irrigation_manager" not in sys.modules:
    pkg = types.ModuleType("irrigation_manager")
    pkg.__path__ = [str(_CC / "irrigation_manager")]
    sys.modules["irrigation_manager"] = pkg


@pytest.fixture
def skip_manifest_dependencies(hass):
    """Mark the manifest's dependencies as loaded without setting them up.

    frontend needs the hass_frontend package, which isn't installed in the test
    environment. Request this in HA tests that set up the integration; tests of
    the panel itself should mock hass.http / panel_custom instead.
    """
    for component in ("http", "frontend", "panel_custom", "websocket_api"):
        hass.config.components.add(component)


@pytest.fixture
async def load_translations(hass, enable_custom_integrations):
    """Cache the integration's strings and count it as set up, as setting up an entry does.

    A translated error reads as its English message only when its integration
    is set up and its strings are cached; otherwise str(err) is the translation
    key. For test modules that build runners, drivers or AI calls without
    setting up the integration. Don't use it where a test sets the integration
    up: it would already count as set up.
    """
    from homeassistant.helpers import translation  # noqa: PLC0415 — keeps conftest HA-free

    await translation.async_load_integrations(hass, {"irrigation_manager"})
    hass.config.components.add("irrigation_manager")
