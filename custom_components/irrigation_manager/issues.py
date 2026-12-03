"""Repair issue for a schedule whose zone entities no longer exist.

A zone that was deleted, or renamed to a new entity id, makes every run fail
on that zone until the schedule is edited. The issue names the missing zones
and points to Configure. It is checked once Home Assistant has started (so
zones from integrations that load later aren't reported) and again whenever
the entity registry creates, removes or renames one of the schedule's zones.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.helpers.start import async_at_started

from .const import DOMAIN, merged_config, zone_entity_ids

if TYPE_CHECKING:
    from . import IrrigationConfigEntry

ISSUE_MISSING_ZONES = "missing_zones"


def missing_zones_issue_id(entry_id: str) -> str:
    return f"{ISSUE_MISSING_ZONES}_{entry_id}"


@callback
def async_check_zones(hass: HomeAssistant, entry: IrrigationConfigEntry) -> None:
    """Create or clear the missing-zones issue for `entry`.

    A zone counts as missing when it has neither a state nor an entity
    registry entry. An entity whose integration failed to load still has its
    registry entry, so it isn't reported.
    """
    registry = er.async_get(hass)
    missing = [
        entity_id
        for entity_id in zone_entity_ids(merged_config(entry))
        if hass.states.get(entity_id) is None and registry.async_get(entity_id) is None
    ]
    issue_id = missing_zones_issue_id(entry.entry_id)
    if not missing:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_MISSING_ZONES,
        translation_placeholders={"name": entry.title, "zones": ", ".join(missing)},
    )


@callback
def async_track_zones(hass: HomeAssistant, entry: IrrigationConfigEntry) -> CALLBACK_TYPE:
    """Keep the missing-zones issue current while the entry is loaded.

    The returned callback stops tracking and clears the issue; the next setup
    checks again.
    """

    @callback
    def _check_started(_hass: HomeAssistant) -> None:
        async_check_zones(hass, entry)

    @callback
    def _is_zone_change(event_data: er.EventEntityRegistryUpdatedData) -> bool:
        zones = zone_entity_ids(merged_config(entry))
        data: dict[str, Any] = dict(event_data)
        return data["entity_id"] in zones or data.get("old_entity_id") in zones

    @callback
    def _registry_updated(_event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        async_check_zones(hass, entry)

    unsub_started = async_at_started(hass, _check_started)
    unsub_registry = hass.bus.async_listen(
        er.EVENT_ENTITY_REGISTRY_UPDATED, _registry_updated, event_filter=_is_zone_change
    )

    @callback
    def _stop() -> None:
        unsub_started()
        unsub_registry()
        ir.async_delete_issue(hass, DOMAIN, missing_zones_issue_id(entry.entry_id))

    return _stop
