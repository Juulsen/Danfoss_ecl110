"""Config flow for the Danfoss ECL Comfort 110 Modbus integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_TIMEOUT
from homeassistant.helpers import selector

from .plant import ACTUATORS, CONNECTIONS, EMITTERS, TYPES_BY_APPLICATION, VALVES, normalize_plant
from .const import (
    APPLICATIONS,
    CONF_APPLICATION,
    CONF_DEVICE_ID,
    CONF_PLANT,
    CONF_REQUEST_DELAY,
    CONF_SCAN_INTERVAL,
    DEFAULT_APPLICATION,
    DEFAULT_DEVICE_ID,
    DEFAULT_HOST,
    DEFAULT_PORT,
    DEFAULT_REQUEST_DELAY,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TIMEOUT,
    DOMAIN,
)
from .modbus_client import (
    Ecl110ModbusClient,
    EclConnectionError,
    EclModbusError,
    EclReadError,
)

_LOGGER = logging.getLogger(__name__)

TEST_REGISTER = 11200
MIN_SCAN_INTERVAL = 5


def _config_schema(defaults: dict[str, Any]) -> vol.Schema:
    """Return the user/reconfigure form schema."""

    return vol.Schema(
        {
            vol.Optional("schedule_enabled", default=defaults.get("schedule_enabled", False)): bool,
            vol.Optional("room_temperature_enabled", default=defaults.get("room_temperature_enabled", False)): bool,
            vol.Required(
                CONF_HOST,
                default=defaults.get(CONF_HOST, DEFAULT_HOST),
            ): str,
            vol.Required(
                CONF_PORT,
                default=defaults.get(CONF_PORT, DEFAULT_PORT),
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            vol.Required(
                CONF_DEVICE_ID,
                default=defaults.get(CONF_DEVICE_ID, DEFAULT_DEVICE_ID),
            ): selector.NumberSelector(selector.NumberSelectorConfig(
                min=0, max=247, step=1, mode=selector.NumberSelectorMode.BOX,
            )),
            vol.Required(
                CONF_APPLICATION,
                default=defaults.get(
                    CONF_APPLICATION,
                    DEFAULT_APPLICATION,
                ),
            ): vol.In(APPLICATIONS),
            vol.Required(
                CONF_SCAN_INTERVAL,
                default=defaults.get(
                    CONF_SCAN_INTERVAL,
                    int(DEFAULT_SCAN_INTERVAL.total_seconds()),
                ),
            ): vol.All(
                vol.Coerce(int),
                vol.Range(min=MIN_SCAN_INTERVAL, max=3600),
            ),
            vol.Required(
                CONF_TIMEOUT,
                default=defaults.get(CONF_TIMEOUT, DEFAULT_TIMEOUT),
            ): vol.All(vol.Coerce(float), vol.Range(min=1, max=60)),
            vol.Required(
                CONF_REQUEST_DELAY,
                default=defaults.get(
                    CONF_REQUEST_DELAY,
                    DEFAULT_REQUEST_DELAY,
                ),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=5)),
        }
    )


async def _async_validate_connection(data: dict[str, Any]) -> None:
    """Connect and perform one harmless FC03 read of S1."""

    client = Ecl110ModbusClient(
        host=data[CONF_HOST].strip(),
        port=data[CONF_PORT],
        device_id=data[CONF_DEVICE_ID],
        timeout=data[CONF_TIMEOUT],
        request_delay=data[CONF_REQUEST_DELAY],
    )
    try:
        await client.async_read_holding_registers(
            address=TEST_REGISTER,
            count=1,
        )
        if data.get("schedule_enabled"):
            for address in (1109, 1119, 1129, 1139, 1149, 1159, 1169):
                await client.async_read_holding_registers(address=address, count=4)
    finally:
        await client.async_close()


class Ecl110ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle ECL110 configuration through the Home Assistant UI."""

    VERSION = 1
    MINOR_VERSION = 1

    def _matching_entry(
        self,
        data: dict[str, Any],
        *,
        exclude_entry_id: str | None = None,
    ) -> config_entries.ConfigEntry[Any] | None:
        """Find an existing entry for the same gateway and device ID."""

        normalized_host = data[CONF_HOST].strip().lower()
        for entry in self._async_current_entries():
            if entry.entry_id == exclude_entry_id:
                continue
            if (
                str(entry.data.get(CONF_HOST, "")).strip().lower()
                == normalized_host
                and int(entry.data.get(CONF_PORT, DEFAULT_PORT))
                == data[CONF_PORT]
                and int(
                    entry.data.get(CONF_DEVICE_ID, DEFAULT_DEVICE_ID)
                )
                == data[CONF_DEVICE_ID]
            ):
                return entry
        return None

    async def _async_test_input(
        self,
        user_input: dict[str, Any],
    ) -> dict[str, str]:
        """Normalize and validate form data, returning form errors."""

        user_input[CONF_HOST] = user_input[CONF_HOST].strip()
        if not user_input[CONF_HOST]:
            return {"base": "cannot_connect"}
        user_input[CONF_DEVICE_ID] = int(user_input[CONF_DEVICE_ID])
        try:
            await _async_validate_connection(user_input)
        except EclConnectionError:
            return {"base": "cannot_connect"}
        except EclReadError:
            return {"base": "cannot_read"}
        except EclModbusError:
            return {"base": "modbus_error"}
        except Exception:  # noqa: BLE001 - config flows must remain usable.
            _LOGGER.exception("Unexpected exception validating ECL110")
            return {"base": "unknown"}
        return {}

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Create a new ECL110 config entry."""

        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await self._async_test_input(user_input)
            if not errors:
                if self._matching_entry(user_input) is not None:
                    return self.async_abort(reason="already_configured")

                title = (
                    f"ECL110 Modbus "
                    f"({user_input[CONF_HOST]} / "
                    f"ID {user_input[CONF_DEVICE_ID]})"
                )
                return self.async_create_entry(
                    title=title,
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_config_schema(user_input or {}),
            errors=errors,
        )

    async def async_step_reconfigure(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Change connection settings and reload the entry."""

        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = await self._async_test_input(user_input)
            if not errors:
                if (
                    self._matching_entry(
                        user_input,
                        exclude_entry_id=entry.entry_id,
                    )
                    is not None
                ):
                    return self.async_abort(reason="already_configured")

                options = dict(entry.options)
                options[CONF_SCAN_INTERVAL] = int(user_input[CONF_SCAN_INTERVAL])
                # The update listener reloads once. Reload here as well would
                # run setup twice while the listener is registered.
                return self.async_update_and_abort(
                    entry,
                    data_updates=user_input,
                    options=options,
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_config_schema(user_input or dict(entry.data)),
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Plant setup stored on the config entry."""

        del config_entry
        return Ecl110OptionsFlow()


class Ecl110OptionsFlow(config_entries.OptionsFlow):
    """Plant wizard plus read interval. Connection settings stay in reconfigure."""

    def __init__(self) -> None:
        """Hold the in-progress plant between steps."""

        self._plant: dict[str, Any] = {}

    def _stored(self) -> dict[str, Any]:
        current = self.config_entry.options.get(CONF_PLANT)
        return normalize_plant(current if isinstance(current, dict) else None)

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Plant wizard or read interval. Connection settings stay in reconfigure."""

        del user_input
        return self.async_show_menu(
            step_id="init",
            menu_options=["plant_app", "scan_interval"],
        )

    async def async_step_scan_interval(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Store the Modbus poll interval. The update listener reloads the entry."""

        if user_input is not None:
            seconds = int(user_input[CONF_SCAN_INTERVAL])
            return self.async_create_entry(
                title="",
                data={**self.config_entry.options, CONF_SCAN_INTERVAL: seconds},
            )
        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL,
            self.config_entry.data.get(
                CONF_SCAN_INTERVAL,
                int(DEFAULT_SCAN_INTERVAL.total_seconds()),
            ),
        )
        return self.async_show_form(
            step_id="scan_interval",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=int(current),
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=MIN_SCAN_INTERVAL,
                            max=3600,
                            step=1,
                            mode=selector.NumberSelectorMode.BOX,
                            unit_of_measurement="s",
                        )
                    ),
                }
            ),
        )

    async def async_step_plant_app(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Choose application 130 or 116 and a matching plant type."""

        errors: dict[str, str] = {}
        current = {**self._stored(), **self._plant}
        if user_input is not None:
            application = str(user_input["application"])
            plant_type = str(user_input["type"])
            if plant_type not in TYPES_BY_APPLICATION[application]:
                errors["type"] = "plant_type"
            else:
                self._plant = {**current, "application": application, "type": plant_type}
                return await self.async_step_plant_components()
        application = str(current.get("application") or "130")
        if application not in TYPES_BY_APPLICATION:
            application = "130"
        choices = TYPES_BY_APPLICATION[application]
        plant_type = current.get("type") if current.get("type") in choices else choices[0]
        schema = vol.Schema(
            {
                vol.Required("application", default=application): vol.In(["130", "116"]),
                vol.Required("type", default=plant_type): vol.In(
                    ["hex", "direct", "boiler", "dhw_hex", "dhw_fs"]
                ),
            }
        )
        return self.async_show_form(
            step_id="plant_app",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_plant_components(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Actuator, emitters and the parts the diagram should draw."""

        current = {**self._stored(), **self._plant}
        if user_input is not None:
            self._plant = {
                **current,
                "actuator": user_input["actuator"],
                "emitters": user_input.get("emitters", "radiator"),
                "components": list(user_input.get("components") or []),
                "estimate_valve": bool(user_input.get("estimate_valve")),
            }
            return await self.async_step_plant_equipment()
        application = str(self._plant.get("application") or current["application"])
        schema_fields: dict[Any, Any] = {
            vol.Required("actuator", default=current.get("actuator", "gear")): vol.In(ACTUATORS),
            vol.Optional(
                "components",
                default=list(current.get("components") or []),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        "s1",
                        "s2",
                        "s3",
                        "s4",
                        "m1",
                        "p1",
                        "radiator",
                        "floor",
                        "eca",
                        "eca110",
                        "safety",
                        "ext",
                        "fs",
                        "meter",
                    ],
                    multiple=True,
                    mode=selector.SelectSelectorMode.LIST,
                )
            ),
            vol.Optional(
                "estimate_valve",
                default=bool(current.get("estimate_valve")),
            ): bool,
        }
        if application == "130":
            schema_fields[vol.Required("emitters", default=current.get("emitters", "radiator"))] = vol.In(
                EMITTERS
            )
        return self.async_show_form(
            step_id="plant_components",
            data_schema=vol.Schema(schema_fields),
        )

    async def async_step_plant_equipment(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Drawing choices only. Nothing here is written to the controller."""

        current = {**self._stored(), **self._plant}
        if user_input is not None:
            connection = str(user_input["connection"])
            valve = str(user_input["valve"])
            self._plant = {
                **current,
                "connection": connection,
                "valve": valve,
                "veksler": connection == "veksler",
                "ventil_3vejs": valve == "3vejs",
            }
            return await self.async_step_plant_entities()
        return self.async_show_form(
            step_id="plant_equipment",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "connection",
                        default=current.get("connection", "veksler"),
                    ): vol.In(CONNECTIONS),
                    vol.Required(
                        "valve",
                        default=current.get("valve", "3vejs"),
                    ): vol.In(VALVES),
                }
            ),
        )

    async def async_step_plant_entities(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Optional external Home Assistant entities. Heat meters are never on the ECL."""

        current = {**self._stored(), **self._plant}
        entities = current.get("entities") if isinstance(current.get("entities"), dict) else {}
        if user_input is not None:
            plant = normalize_plant(
                {
                    **current,
                    "entities": {
                        "room": user_input.get("room") or None,
                        "heat_power": user_input.get("heat_power") or None,
                        "heat_energy": user_input.get("heat_energy") or None,
                        "heat_flow": user_input.get("heat_flow") or None,
                    },
                    "labels": {
                        "site": user_input.get("site") or "",
                        "consumer": user_input.get("consumer") or "",
                    },
                }
            )
            return self.async_create_entry(
                title="",
                data={**self.config_entry.options, CONF_PLANT: plant},
            )
        sensor = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))
        schema = vol.Schema(
            {
                vol.Optional("room", description={"suggested_value": entities.get("room") or ""}): sensor,
                vol.Optional("heat_power", description={"suggested_value": entities.get("heat_power") or ""}): sensor,
                vol.Optional("heat_energy", description={"suggested_value": entities.get("heat_energy") or ""}): sensor,
                vol.Optional("heat_flow", description={"suggested_value": entities.get("heat_flow") or ""}): sensor,
                vol.Optional("site", default=(current.get("labels") or {}).get("site", "")): str,
                vol.Optional("consumer", default=(current.get("labels") or {}).get("consumer", "")): str,
            }
        )
        return self.async_show_form(step_id="plant_entities", data_schema=schema)
