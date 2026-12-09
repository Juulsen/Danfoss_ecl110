"""Orphaned weekly-schedule select cleanup without a live Home Assistant."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components/danfoss_ecl110_modbus"
PREFIX = "select_contract"


class Base:
    @classmethod
    def __class_getitem__(cls, item):
        return cls


def module(name, **values):
    result = types.ModuleType(name)
    result.__dict__.update(values)
    return result


class RegistryEntry:
    def __init__(self, entity_id, unique_id, domain, config_entry_id="entry"):
        self.entity_id = entity_id
        self.unique_id = unique_id
        self.domain = domain
        self.config_entry_id = config_entry_id


class Registry:
    def __init__(self, entries):
        self.entries = list(entries)
        self.removed = []

    def async_remove(self, entity_id):
        self.removed.append(entity_id)
        self.entries = [item for item in self.entries if item.entity_id != entity_id]


registry = Registry([])


def async_entries_for_config_entry(reg, entry_id):
    return list(reg.entries)


package = module(PREFIX, __path__=[str(ROOT)])
stubs = {
    PREFIX: package,
    "homeassistant.components.select": module(
        "homeassistant.components.select", SelectEntity=type("SelectEntity", (), {})
    ),
    "homeassistant.config_entries": module(
        "homeassistant.config_entries", ConfigEntry=Base
    ),
    "homeassistant.core": module("homeassistant.core", HomeAssistant=Base),
    "homeassistant.helpers": module("homeassistant.helpers"),
    "homeassistant.helpers.entity_registry": module(
        "homeassistant.helpers.entity_registry",
        async_get=lambda hass: registry,
        async_entries_for_config_entry=async_entries_for_config_entry,
    ),
    "homeassistant.helpers.entity_platform": module(
        "homeassistant.helpers.entity_platform",
        AddConfigEntryEntitiesCallback=object,
    ),
}
# Reuse the register map loaded by the decoding tests when present.
from test_register_decoding import registers  # noqa: E402

stubs[PREFIX + ".registers"] = registers
stubs[PREFIX + ".entity"] = module(
    PREFIX + ".entity",
    Ecl110WritableEntity=type("Ecl110WritableEntity", (), {}),
    configured_application=lambda entry: entry.data.get("application"),
    coordinator_from_entry=lambda entry: object(),
)

with __import__("unittest.mock").mock.patch.dict(sys.modules, stubs):
    spec = importlib.util.spec_from_file_location(PREFIX + ".select", ROOT / "select.py")
    select = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(select)


class ScheduleOrphanTests(unittest.TestCase):
    def setUp(self):
        global registry
        registry = Registry(
            [
                RegistryEntry(
                    "select.teknikrum_ecl_comfort_110_modbus_mandag_start_1",
                    "entry_schedule_monday_start_1_select",
                    "select",
                ),
                RegistryEntry(
                    "select.teknikrum_ecl_comfort_110_modbus_sondag_stop_2",
                    "entry_schedule_sunday_stop_2_select",
                    "select",
                ),
                RegistryEntry(
                    "select.teknikrum_ecl_comfort_110_modbus_operating_mode",
                    "entry_desired_mode_select",
                    "select",
                ),
                RegistryEntry(
                    "sensor.teknikrum_schedule_note",
                    "entry_schedule_monday_start_1",
                    "sensor",
                ),
            ]
        )

    def test_removes_only_schedule_selects(self):
        entry = types.SimpleNamespace(entry_id="entry", data={"schedule_enabled": False})
        select._async_remove_orphaned_schedule_selects(None, entry)
        self.assertEqual(
            registry.removed,
            [
                "select.teknikrum_ecl_comfort_110_modbus_mandag_start_1",
                "select.teknikrum_ecl_comfort_110_modbus_sondag_stop_2",
            ],
        )
        remaining = {item.entity_id for item in registry.entries}
        self.assertIn("select.teknikrum_ecl_comfort_110_modbus_operating_mode", remaining)
        self.assertIn("sensor.teknikrum_schedule_note", remaining)

    def test_removes_only_this_entrys_orphaned_update_entities(self):
        global registry
        registry = Registry(
            [
                RegistryEntry(
                    "update.danfoss_ecl_modbus_update",
                    "old_update",
                    "update",
                    config_entry_id="entry",
                ),
                RegistryEntry(
                    "update.other_device_update",
                    "other_update",
                    "update",
                    config_entry_id="other",
                ),
                RegistryEntry(
                    "sensor.teknikrum_ecl_comfort_110_modbus_temperature_s3",
                    "entry_temperature_s3",
                    "sensor",
                    config_entry_id="entry",
                ),
            ]
        )
        entry = types.SimpleNamespace(entry_id="entry", data={})
        with self.assertLogs(select._LOGGER, level="WARNING") as caught:
            select._async_remove_orphaned_update_entities(None, entry)
        self.assertEqual(registry.removed, ["update.danfoss_ecl_modbus_update"])
        self.assertIn("update.danfoss_ecl_modbus_update", caught.output[0])
        remaining = {item.entity_id for item in registry.entries}
        self.assertIn("update.other_device_update", remaining)
        self.assertIn(
            "sensor.teknikrum_ecl_comfort_110_modbus_temperature_s3",
            remaining,
        )


if __name__ == "__main__":
    unittest.main()
