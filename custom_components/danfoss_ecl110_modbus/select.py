"""Select controls for verified ECL110 settings."""

from __future__ import annotations

import logging
from typing import Any, Final

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import (
    Ecl110WritableEntity,
    configured_application,
    coordinator_from_entry,
)
from .registers import SAFE_WRITABLE_REGISTERS_BY_KEY, EclRegister

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES: Final = 0
SELECT_KEYS: Final = tuple(
    key for key, r in SAFE_WRITABLE_REGISTERS_BY_KEY.items()
    if r.verified_write_values is not None and key != "daylight_saving"
)


def _async_remove_orphaned_schedule_selects(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
) -> None:
    """Drop leftover weekly-program selects when the opt-in flag is off."""

    registry = er.async_get(hass)
    removed: list[str] = []
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        unique_id = entity.unique_id or ""
        if (
            entity.domain == "select"
            and "_schedule_" in unique_id
            and unique_id.endswith("_select")
        ):
            registry.async_remove(entity.entity_id)
            removed.append(entity.entity_id)
    if removed:
        _LOGGER.warning(
            "Removed %s leftover weekly-schedule select entities because "
            "schedule_enabled is off: %s",
            len(removed),
            ", ".join(removed),
        )


def _async_remove_orphaned_update_entities(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
) -> None:
    """Remove update entities this config entry no longer describes.

    Only rows returned for this entry are considered, and a row whose
    config_entry_id points somewhere else is left alone.
    """

    registry = er.async_get(hass)
    removed: list[str] = []
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        owner = getattr(entity, "config_entry_id", None)
        if owner is not None and owner != entry.entry_id:
            continue
        if entity.domain != "update":
            continue
        registry.async_remove(entity.entity_id)
        removed.append(entity.entity_id)
    if removed:
        _LOGGER.warning(
            "Removed %s orphaned update entities with no current description: %s",
            len(removed),
            ", ".join(removed),
        )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up verified select controls."""

    coordinator = coordinator_from_entry(entry)
    application = configured_application(entry)
    schedule_enabled = bool(entry.data.get("schedule_enabled", False))
    async_add_entities(
        Ecl110Select(coordinator, entry, SAFE_WRITABLE_REGISTERS_BY_KEY[key])
        for key in SELECT_KEYS
        if SAFE_WRITABLE_REGISTERS_BY_KEY[key].supports_application(application)
        and (not SAFE_WRITABLE_REGISTERS_BY_KEY[key].write_application
             or SAFE_WRITABLE_REGISTERS_BY_KEY[key].write_application == application)
        and (not key.startswith("schedule_") or schedule_enabled)
    )
    if not schedule_enabled:
        _async_remove_orphaned_schedule_selects(hass, entry)
    _async_remove_orphaned_update_entities(hass, entry)


class Ecl110Select(Ecl110WritableEntity, SelectEntity):
    """One whitelisted ECL110 selection."""

    def __init__(self, coordinator, entry, register: EclRegister) -> None:
        """Initialize a select from verified raw-value options."""

        super().__init__(
            coordinator=coordinator,
            entry=entry,
            register=register,
            platform_suffix="select",
        )
        self._values = dict(register.verified_write_values or {})
        self._reverse_values = {option: raw for raw, option in self._values.items()}
        self._attr_options = list(self._reverse_values)
        self._attr_translation_key = f"{register.key}_control"

    @property
    def current_option(self) -> str | None:
        """Return the option matching the current raw value."""

        return self._values.get(self.raw_value)

    async def async_select_option(self, option: str) -> None:
        """Write a selected verified option."""

        if option not in self._reverse_values:
            raise ValueError(f"Unsupported option: {option}")
        await self.async_write_raw(self._reverse_values[option])
