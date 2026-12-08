"""Home Assistant sensor for the estimated ECL 110 valve position."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, INTEGRATION_AUTHOR, MODEL
from .coordinator import Ecl110DataUpdateCoordinator
from .valve_estimate import VALVE_OUTPUT_SAMPLED_AT, ValveEstimate, step

_MISSING_STATES = {STATE_UNKNOWN, STATE_UNAVAILABLE, "none", "unknown", "unavailable", ""}


class ValveEstimateStored(ExtraStoredData):
    """Persisted percent and the last travel time. Never a default of 50."""

    def __init__(
        self,
        position: float | None,
        run_time_s: float | None,
    ) -> None:
        """Store the calibrated percent and the travel time used to reach it."""

        self.position = position
        self.run_time_s = run_time_s

    def as_dict(self) -> dict[str, float | None]:
        """Serialize for RestoreEntity."""

        return {"position": self.position, "run_time_s": self.run_time_s}


def _optional_percent(value: Any) -> float | None:
    """Return a percent inside 0–100, or None."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if 0.0 <= number <= 100.0:
        return number
    return None


def _optional_run_time(value: Any) -> float | None:
    """Return a travel time inside the menu 6186 range, or None."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if 5.0 <= number <= 250.0:
        return number
    return None


class Ecl110ValvePositionSensor(
    CoordinatorEntity[Ecl110DataUpdateCoordinator],
    RestoreEntity,
    SensorEntity,
):
    """Percent estimated from output on-time. Unknown until an end-stop."""

    _attr_has_entity_name = True
    _attr_translation_key = "valve_position_estimate"
    _attr_native_unit_of_measurement = "%"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _attr_icon = "mdi:valve"
    _attr_entity_registry_enabled_default = True

    def __init__(
        self,
        *,
        coordinator: Ecl110DataUpdateCoordinator,
        entry: ConfigEntry[Any],
    ) -> None:
        """Subscribe to the open output, close output and motor travel time."""

        super().__init__(
            coordinator,
            context=(
                "valve_open_signal",
                "valve_close_signal",
                "valve_running_time",
            ),
        )
        self._entry = entry
        device_identifier = entry.unique_id or entry.entry_id
        self._attr_unique_id = f"{device_identifier}_valve_position_estimate"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_identifier)},
            name=entry.title or "ECL110 Modbus",
            manufacturer=INTEGRATION_AUTHOR,
            model=MODEL,
        )
        self._estimate = ValveEstimate()
        self._restoring = False

    async def async_added_to_hass(self) -> None:
        """Restore a calibrated percent before the first sample is applied."""

        self._restoring = True
        await super().async_added_to_hass()
        await self._async_restore()
        self._restoring = False
        self._consume_sample()
        self.async_write_ha_state()

    async def _async_restore(self) -> None:
        """Load the last percent. An unknown state stays unknown."""

        position: float | None = None
        run_time: float | None = None
        extra = await self.async_get_last_extra_data()
        if extra is not None:
            data = extra.as_dict()
            position = _optional_percent(data.get("position"))
            run_time = _optional_run_time(data.get("run_time_s"))
        if position is None:
            last = await self.async_get_last_state()
            if last is not None and last.state not in _MISSING_STATES:
                try:
                    position = _optional_percent(float(last.state))
                except ValueError:
                    position = None
        self._estimate = ValveEstimate(position=position, run_time_s=run_time)

    @property
    def extra_restore_state_data(self) -> ValveEstimateStored:
        """Persist the percent and travel time across restarts."""

        return ValveEstimateStored(
            self._estimate.position,
            self._estimate.run_time_s,
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Integrate a new output sample. Skip the update that runs mid-restore."""

        if self._restoring:
            return
        self._consume_sample()
        super()._handle_coordinator_update()

    def _consume_sample(self) -> None:
        """Step the integrator when the output sample timestamp changes."""

        data = self.coordinator.data
        if not isinstance(data, Mapping):
            return
        sample_at = data.get(VALVE_OUTPUT_SAMPLED_AT)
        registers = data.get("registers")
        if not isinstance(sample_at, (int, float)) or not isinstance(registers, Mapping):
            return
        if isinstance(sample_at, bool):
            return
        self._estimate = step(
            self._estimate,
            open_raw=_raw(registers.get("valve_open_signal")),
            close_raw=_raw(registers.get("valve_close_signal")),
            run_raw=_raw(registers.get("valve_running_time")),
            sample_at=float(sample_at),
        )

    @property
    def native_value(self) -> float | None:
        """Return the estimated percent, or None while it is not calibrated."""

        if self._estimate.position is None:
            return None
        return round(self._estimate.position, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Mark the value as an estimate and tell whether calibration happened."""

        calibrated = self._estimate.calibrated
        return {
            "ecl_device": self._entry.entry_id,
            "register_key": "valve_position_estimate",
            "estimate": True,
            "calibrated": calibrated,
            "calibration": "calibrated" if calibrated else "not_yet_calibrated",
            "run_time_s": self._estimate.run_time_s,
            "modbus_registers": "4100 open, 4101 close, 11185 travel time",
        }


def _raw(value: Any) -> int | None:
    """Return an int register value, or None when the poll did not include it."""

    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None
