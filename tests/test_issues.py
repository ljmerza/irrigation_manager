"""Repair issue for zones whose entities no longer exist."""
from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.irrigation_manager.const import (
    CONF_FREQUENCY,
    CONF_NAME,
    CONF_SKIP_CONDITIONS,
    CONF_START_MODE,
    CONF_START_TIME,
    CONF_WEEKDAYS,
    CONF_ZONE_ENTITY,
    CONF_ZONE_MINUTES,
    CONF_ZONE_MODE,
    CONF_ZONES,
    DOMAIN,
)
from custom_components.irrigation_manager.issues import missing_zones_issue_id
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir

ZONE_A = "valve.zone_a"  # a registered entity
ZONE_B = "switch.zone_b"  # a state-only entity (no unique_id)


def make_config(**overrides: Any) -> dict[str, Any]:
    config: dict[str, Any] = {
        CONF_NAME: "Front lawn",
        CONF_ZONES: [
            {CONF_ZONE_ENTITY: ZONE_A, CONF_ZONE_MINUTES: 10},
            {CONF_ZONE_ENTITY: ZONE_B, CONF_ZONE_MINUTES: 5},
        ],
        CONF_ZONE_MODE: "sequential",
        CONF_FREQUENCY: "weekdays",
        CONF_WEEKDAYS: list(range(7)),
        CONF_START_MODE: "time",
        CONF_START_TIME: "06:00:00",
        CONF_SKIP_CONDITIONS: [],
    }
    config.update(overrides)
    return config


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations, skip_manifest_dependencies):
    """Let the test hass load integrations from custom_components/."""
    return


@pytest.fixture(autouse=True)
def no_panel():
    with (
        patch(
            "custom_components.irrigation_manager.panel.async_register_panel",
            new_callable=AsyncMock,
        ),
        patch("custom_components.irrigation_manager.panel.async_unregister_panel"),
        patch("custom_components.irrigation_manager.websocket_api.async_setup"),
    ):
        yield


@pytest.fixture
def zone_a(hass: HomeAssistant) -> er.RegistryEntry:
    registry_entry = er.async_get(hass).async_get_or_create(
        "valve", "demo", "zone_a", suggested_object_id="zone_a"
    )
    assert registry_entry.entity_id == ZONE_A
    hass.states.async_set(ZONE_A, "closed")
    return registry_entry


async def setup_entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Front lawn", data=make_config())
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def issue(hass: HomeAssistant, entry: MockConfigEntry) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, missing_zones_issue_id(entry.entry_id))


async def test_no_issue_when_every_zone_exists(
    hass: HomeAssistant, zone_a: er.RegistryEntry
) -> None:
    hass.states.async_set(ZONE_B, "off")
    entry = await setup_entry(hass)
    assert issue(hass, entry) is None


async def test_issue_lists_missing_zones(hass: HomeAssistant, zone_a: er.RegistryEntry) -> None:
    entry = await setup_entry(hass)  # switch.zone_b has no state and no registry entry

    found = issue(hass, entry)
    assert found is not None
    assert found.translation_key == "missing_zones"
    assert found.severity is ir.IssueSeverity.WARNING
    assert not found.is_fixable
    assert found.translation_placeholders == {"name": "Front lawn", "zones": ZONE_B}


async def test_zone_with_registry_entry_but_no_state_is_not_missing(
    hass: HomeAssistant,
) -> None:
    # Its integration failed to load: registry entry, no state.
    er.async_get(hass).async_get_or_create("valve", "demo", "zone_a", suggested_object_id="zone_a")
    hass.states.async_set(ZONE_B, "off")
    entry = await setup_entry(hass)
    assert issue(hass, entry) is None


async def test_issue_follows_registry_removes_renames_and_creates(
    hass: HomeAssistant, zone_a: er.RegistryEntry
) -> None:
    hass.states.async_set(ZONE_B, "off")
    entry = await setup_entry(hass)
    registry = er.async_get(hass)

    # Renamed to a new entity id: the schedule's zone is gone.
    hass.states.async_remove(ZONE_A)
    registry.async_update_entity(ZONE_A, new_entity_id="valve.back_bed")
    await hass.async_block_till_done()
    found = issue(hass, entry)
    assert found is not None
    assert found.translation_placeholders["zones"] == ZONE_A

    # Renamed back: the issue clears.
    registry.async_update_entity("valve.back_bed", new_entity_id=ZONE_A)
    await hass.async_block_till_done()
    assert issue(hass, entry) is None

    # Removed.
    registry.async_remove(ZONE_A)
    await hass.async_block_till_done()
    assert issue(hass, entry) is not None

    # Created again.
    registry.async_get_or_create("valve", "demo", "zone_a_new", suggested_object_id="zone_a")
    await hass.async_block_till_done()
    assert issue(hass, entry) is None


async def test_other_registry_changes_are_ignored(
    hass: HomeAssistant, zone_a: er.RegistryEntry
) -> None:
    entry = await setup_entry(hass)
    assert issue(hass, entry) is not None

    with patch(
        "custom_components.irrigation_manager.issues.async_check_zones"
    ) as check:
        er.async_get(hass).async_get_or_create("switch", "demo", "porch")
        await hass.async_block_till_done()
    check.assert_not_called()


async def test_check_waits_for_home_assistant_to_start(
    hass: HomeAssistant, zone_a: er.RegistryEntry
) -> None:
    hass.set_state(CoreState.starting)
    entry = await setup_entry(hass)
    # switch.zone_b may still be loading.
    assert issue(hass, entry) is None

    await hass.async_start()
    await hass.async_block_till_done()
    assert issue(hass, entry) is not None


async def test_unload_clears_the_issue(hass: HomeAssistant, zone_a: er.RegistryEntry) -> None:
    entry = await setup_entry(hass)
    assert issue(hass, entry) is not None

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert issue(hass, entry) is None
