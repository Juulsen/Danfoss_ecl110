"""Data update coordinator for the Danfoss ECL Comfort 110."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import asyncio
from dataclasses import dataclass
from datetime import timedelta
import logging
from time import monotonic
from typing import Any, Final

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .const import (
    APPLICATION_ALL,
    DEFAULT_POLL_REGISTER_KEYS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_READ_BLOCK_SIZE,
)
from .modbus_client import Ecl110ModbusClient, EclModbusError
from .registers import (
    EclRegister,
    REGISTERS_BY_KEY,
    SENSOR_REGISTERS,
)
from .valve_estimate import (
    VALVE_FAST_POLL_MIN_GAP_S,
    VALVE_FAST_POLL_SECONDS,
    VALVE_OUTPUT_SAMPLED_AT,
)

_LOGGER = logging.getLogger(__name__)


async def async_integration_version(hass: HomeAssistant) -> str:
    """Return the version Home Assistant already loaded for this integration."""

    from homeassistant.loader import async_get_integration

    integration = await async_get_integration(hass, DOMAIN)
    return str(integration.version)


async def async_log_integration_version(hass: HomeAssistant) -> None:
    """Log the version once at warning so a WARNING-only log still shows it."""

    _LOGGER.warning(
        "Danfoss ECL110 Modbus %s",
        await async_integration_version(hass),
    )

CoordinatorData = dict[str, Any]
_SENSOR_REGISTERS_BY_KEY: Final = {
    register.key: register for register in SENSOR_REGISTERS
}


@dataclass(frozen=True, slots=True)
class RegisterReadBlock:
    """One contiguous Modbus holding-register request."""

    start_address: int
    registers: tuple[EclRegister, ...]

    @property
    def count(self) -> int:
        """Number of registers in the contiguous block."""

        return len(self.registers)


def build_read_blocks(
    registers: Iterable[EclRegister],
    *,
    max_block_size: int = MAX_READ_BLOCK_SIZE,
) -> tuple[RegisterReadBlock, ...]:
    """Group only strictly adjacent addresses into bounded read blocks."""

    if max_block_size < 1:
        raise ValueError("max_block_size must be at least 1")

    ordered = sorted(
        {register.address: register for register in registers}.values(),
        key=lambda register: register.address,
    )
    if not ordered:
        return ()

    blocks: list[RegisterReadBlock] = []
    current: list[EclRegister] = [ordered[0]]

    for register in ordered[1:]:
        previous = current[-1]
        is_adjacent = register.address == previous.address + 1
        if is_adjacent and len(current) < max_block_size:
            current.append(register)
            continue

        blocks.append(
            RegisterReadBlock(
                start_address=current[0].address,
                registers=tuple(current),
            )
        )
        current = [register]

    blocks.append(
        RegisterReadBlock(
            start_address=current[0].address,
            registers=tuple(current),
        )
    )
    return tuple(blocks)


class Ecl110DataUpdateCoordinator(
    DataUpdateCoordinator[CoordinatorData]
):
    """Poll active ECL110 sensor registers through one shared client."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        entry: ConfigEntry[Any],
        client: Ecl110ModbusClient,
        application: str | None = None,
        update_interval: timedelta = DEFAULT_SCAN_INTERVAL,
    ) -> None:
        """Initialize the coordinator."""

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=update_interval,
            always_update=False,
        )
        self.client = client
        self._operation_lock = asyncio.Lock()
        self._fast_poll_task: asyncio.Task[None] | None = None
        self._fast_poll_stopping = False
        self._stop_unsub: Any = None
        self._valve_fast_poll_failure_logged = False
        self.application = (
            None
            if application in (None, APPLICATION_ALL)
            else str(application)
        )

    async def _async_setup(self) -> None:
        """Connect once before the first coordinator refresh."""

        try:
            await self.client.async_connect()
        except EclModbusError as err:
            raise UpdateFailed(str(err)) from err

    def _requested_registers(self) -> tuple[EclRegister, ...]:
        """Return registers used by enabled coordinator entities."""

        contexts = {
            str(key)
            for context in self.async_contexts()
            if context is not None
            for key in (context if isinstance(context, tuple) else (context,))
        }

        # No entities are subscribed during the first config-entry refresh.
        # Start with the four safe temperature inputs.
        if not contexts:
            contexts.update(DEFAULT_POLL_REGISTER_KEYS)

        registers = (
            _SENSOR_REGISTERS_BY_KEY[key]
            for key in contexts
            if key in _SENSOR_REGISTERS_BY_KEY
        )
        return tuple(
            register
            for register in registers
            if register.readable
            and register.supports_application(self.application)
        )

    async def _async_update_data(self) -> CoordinatorData:
        """Read active registers and expose raw values by register key."""
        async with self._operation_lock:
            return await self._async_read_data()

    async def _async_read_data(self) -> CoordinatorData:
        """Read a complete poll without interleaving setting writes."""

        requested = self._requested_registers()
        blocks = build_read_blocks(requested)
        raw_values: dict[str, int] = {}

        try:
            for block in blocks:
                values = await self.client.async_read_holding_registers(
                    address=block.start_address,
                    count=block.count,
                )
                for register, raw_value in zip(
                    block.registers,
                    values,
                    strict=True,
                ):
                    raw_values[register.key] = raw_value
        except EclModbusError as err:
            raise UpdateFailed(
                f"Error communicating with ECL110 device "
                f"{self.client.device_id}: {err}"
            ) from err

        data: CoordinatorData = {
            "registers": raw_values,
            "device_id": self.client.device_id,
            "application": self.application or APPLICATION_ALL,
        }
        self._stamp_valve_outputs(data, raw_values)
        return data

    def start_valve_fast_poll(self) -> None:
        """Start the 5 s output poll after the first full refresh has returned.

        ``entry.async_create_background_task`` does not block startup.
        ``hass.async_create_task`` does: bootstrap waits until the task
        finishes, and this loop never finishes, so setup sat at
        ``_async_fast_poll_loop`` until the startup timeout. The task is
        cancelled when the config entry unloads and from ``async_shutdown``.
        When the scan interval is already 5 s or faster, the main poll is
        the only sample.
        """

        task = self._fast_poll_task
        if task is not None and not task.done():
            return
        interval = self.update_interval.total_seconds() if self.update_interval else 0
        if interval <= VALVE_FAST_POLL_SECONDS:
            return
        entry = self.config_entry
        if entry is None:
            return
        self._fast_poll_stopping = False
        self._listen_for_homeassistant_stop()
        self._fast_poll_task = entry.async_create_background_task(
            self.hass,
            self._async_fast_poll_loop(),
            name="ECL110 valve output poll",
            eager_start=False,
        )

    def _listen_for_homeassistant_stop(self) -> None:
        """Cancel the loop on HA stop, which is before the final-write stage.

        Config-entry background tasks are cancelled when the entry unloads.
        Unload runs after the final-write shutdown stage, so the loop was
        still running when Home Assistant checked that stage.
        """

        if getattr(self, "_stop_unsub", None) is not None:
            return
        bus = getattr(self.hass, "bus", None)
        if bus is None:
            return
        self._stop_unsub = bus.async_listen(
            EVENT_HOMEASSISTANT_STOP,
            self._async_on_homeassistant_stop,
        )

    async def _async_on_homeassistant_stop(self, event: Event | None) -> None:
        """Stop the valve poll as soon as Home Assistant is stopping."""

        del event
        await self._async_cancel_fast_poll()

    def _valve_outputs_requested(self) -> bool:
        """Return whether an entity is subscribed to both valve outputs."""

        requested = {register.key for register in self._requested_registers()}
        return "valve_open_signal" in requested and "valve_close_signal" in requested

    def _valve_sample_is_fresh(self) -> bool:
        """Return whether the main poll just read the valve outputs."""

        if not isinstance(self.data, Mapping):
            return False
        sample_at = self.data.get(VALVE_OUTPUT_SAMPLED_AT)
        if isinstance(sample_at, bool) or not isinstance(sample_at, (int, float)):
            return False
        return monotonic() - float(sample_at) < VALVE_FAST_POLL_MIN_GAP_S

    async def _async_fast_poll_loop(self) -> None:
        """Read the two valve outputs between full scans.

        ``CancelledError`` is not an ``Exception`` subclass. It is re-raised
        so unload and Home Assistant stop actually end the task. A broad
        ``except Exception`` around the sleep would leave the task running.
        """

        while not self._fast_poll_stopping:
            try:
                await asyncio.sleep(VALVE_FAST_POLL_SECONDS)
            except asyncio.CancelledError:
                raise
            if self._fast_poll_stopping:
                return
            if not self.last_update_success:
                continue
            if not self._valve_outputs_requested() or self._valve_sample_is_fresh():
                continue
            await self._async_sample_valve_outputs()

    async def _async_sample_valve_outputs(self) -> None:
        """Read 4100/4101 and publish them without touching the full-scan timer."""

        if not self.last_update_success:
            return
        try:
            async with self._operation_lock:
                if not self.last_update_success or self._valve_sample_is_fresh():
                    return
                open_raw, close_raw = await self._async_read_valve_pair()
        except EclModbusError as err:
            self._log_valve_fast_poll_failure(err)
            return
        if not self.last_update_success:
            return
        self._valve_fast_poll_failure_logged = False
        self._merge_valve_sample(open_raw, close_raw)
        self.async_update_listeners()

    def _log_valve_fast_poll_failure(self, err: EclModbusError) -> None:
        """Warn once per failure streak. Repeats stay at debug."""

        if self._valve_fast_poll_failure_logged:
            _LOGGER.debug(
                "Valve output poll of registers 4100 and 4101 failed: %s",
                err,
            )
            return
        self._valve_fast_poll_failure_logged = True
        _LOGGER.warning(
            "Valve output poll of registers 4100 and 4101 failed: %s",
            err,
        )

    def _merge_valve_sample(self, open_raw: int, close_raw: int) -> None:
        """Write only 4100 and 4101 into the current data.

        The fast poll must not replace ``self.data`` or the registers
        mapping. A copied snapshot assigned back over the full scan left
        diagnostics with only S1–S4 plus the two valve outputs.
        ``async_set_updated_data`` is also not used: it cancels the scheduled
        refresh and starts the scan interval over.
        """

        data = self.data
        if not isinstance(data, dict):
            return
        registers = data.get("registers")
        if not isinstance(registers, dict):
            registers = {}
            data["registers"] = registers
        registers["valve_open_signal"] = open_raw
        registers["valve_close_signal"] = close_raw
        data[VALVE_OUTPUT_SAMPLED_AT] = monotonic()

    async def _async_read_valve_pair(self) -> tuple[int, int]:
        """Read adjacent holdings 4100 and 4101. Does not touch coordinator data."""

        open_register = REGISTERS_BY_KEY["valve_open_signal"]
        close_register = REGISTERS_BY_KEY["valve_close_signal"]
        if close_register.address != open_register.address + 1:
            raise EclModbusError("Valve open and close registers are not adjacent")
        values = await self.client.async_read_holding_registers(
            address=open_register.address,
            count=2,
        )
        if len(values) != 2:
            raise EclModbusError("Valve output read did not return two registers")
        return int(values[0]), int(values[1])

    @staticmethod
    def _stamp_valve_outputs(
        data: CoordinatorData,
        raw_values: Mapping[str, int],
    ) -> None:
        """Record when this payload actually contains a new output sample."""

        if "valve_open_signal" in raw_values and "valve_close_signal" in raw_values:
            data[VALVE_OUTPUT_SAMPLED_AT] = monotonic()

    async def _async_cancel_fast_poll(self) -> None:
        """Cancel the valve loop and wait until it has left the scheduler."""

        self._fast_poll_stopping = True
        unsub = getattr(self, "_stop_unsub", None)
        if unsub is not None:
            self._stop_unsub = None
            unsub()
        task = self._fast_poll_task
        self._fast_poll_task = None
        if task is None or task.done():
            return
        task.cancel()
        if not isinstance(task, asyncio.Task) or task is asyncio.current_task():
            return
        try:
            await task
        except asyncio.CancelledError:
            return

    async def async_shutdown(self) -> None:
        """Stop scheduled polls, then close the Modbus client."""

        await self._async_cancel_fast_poll()
        await super().async_shutdown()
        await self.client.async_close()

    def raw_register_values(self) -> Mapping[str, int]:
        """Return the latest raw register mapping."""

        if not isinstance(self.data, Mapping):
            return {}
        registers = self.data.get("registers")
        return registers if isinstance(registers, Mapping) else {}

    def register_value(self, key: str) -> int | None:
        """Return the latest raw value for one known register key."""

        if key not in REGISTERS_BY_KEY:
            raise KeyError(key)
        value = self.raw_register_values().get(key)
        return int(value) if value is not None else None

    async def async_write_register(self, key: str, raw_value: int) -> int:
        """Validate, write and publish one verified register value."""
        async with self._operation_lock:
            return await self._async_write_register(key, raw_value)

    async def _async_write_register(self, key: str, raw_value: int) -> int:
        """Write under the shared poll/write operation lock."""

        register = REGISTERS_BY_KEY[key]
        if not register.supports_application(self.application):
            raise ValueError("Register does not belong to this application")
        if register.write_application and self.application != register.write_application:
            raise ValueError(f"Select application {register.write_application} before writing")
        register.validate_raw_write(raw_value)
        if key in ("flow_temperature_min", "flow_temperature_max"):
            other_key = "flow_temperature_max" if key.endswith("min") else "flow_temperature_min"
            other = REGISTERS_BY_KEY[other_key]
            other_raw = (await self.client.async_read_holding_registers(address=other.address))[0]
            if ((key.endswith("min") and raw_value > other_raw)
                    or (key.endswith("max") and raw_value < other_raw)):
                raise ValueError("Minimum flow temperature must not exceed maximum")
        read_back = await self.client.async_write_holding_register(
            address=register.address,
            value=raw_value,
        )

        data = dict(self.data) if isinstance(self.data, Mapping) else {}
        registers = dict(self.raw_register_values())
        registers[key] = read_back
        data["registers"] = registers
        data.setdefault("device_id", self.client.device_id)
        data.setdefault("application", self.application or APPLICATION_ALL)
        self.async_set_updated_data(data)
        return read_back
