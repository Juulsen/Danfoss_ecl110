"""Diagnostics for the Danfoss ECL110 Modbus integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .coordinator import async_integration_version
from .entity import coordinator_from_entry

TO_REDACT = {CONF_HOST}
REDACTED = "**REDACTED**"


def _redact_host_text(value: str, host: str) -> str:
    """Remove the gateway host from a free-text field such as the entry title."""

    if not host:
        return value
    return value.replace(host, REDACTED)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
) -> dict[str, Any]:
    """Return diagnostics for one config entry, with the gateway host redacted."""

    registry = er.async_get(hass)
    host = str(entry.data.get(CONF_HOST, "")).strip()
    coordinator_info: dict[str, Any] | None
    try:
        coordinator = coordinator_from_entry(entry)
    except (AttributeError, TypeError):
        coordinator_info = None
    else:
        coordinator_info = {
            "application": coordinator.application,
            "last_update_success": coordinator.last_update_success,
            "register_keys": sorted(coordinator.raw_register_values()),
        }
    entities = [
        {
            "entity_id": item.entity_id,
            "unique_id": item.unique_id,
            "domain": item.domain,
            "disabled_by": item.disabled_by,
            "original_name": item.original_name,
        }
        for item in er.async_entries_for_config_entry(registry, entry.entry_id)
    ]
    return {
        "version": await async_integration_version(hass),
        "entry": {
            "title": _redact_host_text(entry.title or "", host),
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "flags": {
            "schedule_enabled": bool(entry.data.get("schedule_enabled", False)),
            "room_temperature_enabled": bool(
                entry.data.get("room_temperature_enabled", False)
            ),
        },
        "coordinator": coordinator_info,
        "entity_count": len(entities),
        "entities": entities,
    }
