"""Binary sensors for the ECL 110 valve open and close outputs.

The existing enum sensors keep their entity ids and history. These binary
sensors read the same holding registers (4100 and 4101) and are the on/off
history view. ON means the triac is driving, not that the valve has reached
the end of its stroke, so they have no "opening" device class.
"""

from __future__ import annotations

from typing import Any, Final

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, INTEGRATION_AUTHOR, MODEL
from .coordinator import Ecl110DataUpdateCoordinator
from .entity import configured_application, coordinator_from_entry
from .registers import REGISTERS_BY_KEY
from .valve_estimate import output_is_on

_OUTPUTS: Final = (
    BinarySensorEntityDescription(
        key="valve_open_signal",
        translation_key="valve_opening",
        icon="mdi:valve-open",
    ),
    BinarySensorEntityDescription(
        key="valve_close_signal",
        translation_key="valve_closing",
        icon="mdi:valve-closed",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create one binary sensor per valve output the application exposes."""

    del hass
    coordinator = coordinator_from_entry(entry)
    application = configured_application(entry)
    async_add_entities(
        Ecl110ValveOutputBinarySensor(
            coordinator=coordinator,
            entry=entry,
            description=description,
        )
        for description in _OUTPUTS
        if REGISTERS_BY_KEY[description.key].supports_application(application)
    )


class Ecl110ValveOutputBinarySensor(
    CoordinatorEntity[Ecl110DataUpdateCoordinator],
    BinarySensorEntity,
):
    """On while register 4100 or 4101 reads 1."""

    _attr_has_entity_name = True
    entity_description: BinarySensorEntityDescription

    def __init__(
        self,
        *,
        coordinator: Ecl110DataUpdateCoordinator,
        entry: ConfigEntry[Any],
        description: BinarySensorEntityDescription,
    ) -> None:
        """Subscribe to the same register key as the existing enum sensor."""

        super().__init__(coordinator, context=description.key)
        self.entity_description = description
        self._entry = entry
        self._register = REGISTERS_BY_KEY[description.key]
        device_identifier = entry.unique_id or entry.entry_id
        # Distinct from the enum sensor unique id. The _binary suffix is what
        # the plant wizard and the enable command recognize.
        self._attr_unique_id = f"{device_identifier}_{description.key}_binary"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_identifier)},
            name=entry.title or "ECL110 Modbus",
            manufacturer=INTEGRATION_AUTHOR,
            model=MODEL,
        )

    @property
    def available(self) -> bool:
        """Unavailable when the register was not read or the code is not 0/1."""

        return super().available and output_is_on(self._raw) is not None

    @property
    def is_on(self) -> bool | None:
        """Return True only for raw value 1."""

        return output_is_on(self._raw)

    @property
    def _raw(self) -> int | None:
        """Latest raw value for this output."""

        return self.coordinator.register_value(self._register.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the register so the dashboard card can match the enum sensor."""

        return {
            "ecl_device": self._entry.entry_id,
            "register_key": self._register.key,
            "modbus_register": self._register.address,
            "raw_value": self._raw,
        }
