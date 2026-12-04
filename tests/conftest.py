"""Test bootstrap.

The integration's package __init__ pulls in Home Assistant, which we don't want
to require just to exercise pure scheduling logic. Register a lightweight
`irrigation_manager` namespace package whose __path__ points at the real source
dir, so submodules import without executing the HA-heavy __init__.
"""
from __future__ import annotations

import importlib
import importlib.util
from pathlib import Path
import sys
import types

import pytest

_CC = Path(__file__).resolve().parent.parent / "custom_components"

if "irrigation_manager" not in sys.modules:
    pkg = types.ModuleType("irrigation_manager")
    pkg.__path__ = [str(_CC / "irrigation_manager")]
    sys.modules["irrigation_manager"] = pkg

# The tests import helpers from pytest_homeassistant, core's plugin for HA 2026.11
# and later (requirements_test.txt). The oldest supported HA is only tested by
# pytest-homeassistant-custom-component (requirements_test_min.txt), which ships
# the same helpers under its own name, so point the new name at it there. Add a
# module here when a test imports a new one. Drop this once the minimum HA is
# 2026.11 or later.
if importlib.util.find_spec("pytest_homeassistant") is None:
    for _module in ("", ".common", ".components.recorder.common"):
        sys.modules[f"pytest_homeassistant{_module}"] = importlib.import_module(
            f"pytest_homeassistant_custom_component{_module}"
        )


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Give each test its own config directory.

    pytest_homeassistant's default is tests/testing_config, where setting up
    automation writes the default blueprints into the repo. Only
    pytest_homeassistant requests this fixture.
    """
    return hass_tmp_config_dir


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
