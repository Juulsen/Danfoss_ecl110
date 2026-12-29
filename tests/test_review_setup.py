"""Source contracts for the 0.7.1 setup, reload and reconfigure fixes."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "danfoss_ecl110_modbus"


class ReviewSetupTests(unittest.TestCase):
    def test_full_refresh_runs_after_platforms(self):
        source = (ROOT / "__init__.py").read_text()
        setup = source.split("async def async_setup_entry", 1)[1].split("async def async_unload_entry", 1)[0]
        self.assertLess(setup.index("async_forward_entry_setups"), setup.index("await coordinator.async_refresh()"))
        self.assertIn("entry_data=dict(entry.data)", setup)
        self.assertIn("options=dict(entry.options)", setup)

    def test_plant_only_option_change_does_not_reload(self):
        source = (ROOT / "__init__.py").read_text()
        listener = source.split("async def _async_update_listener", 1)[1]
        self.assertIn("CONF_PLANT", source)
        self.assertIn("_options_without_plant", listener)
        self.assertIn("data_changed or options_changed", listener)

    def test_reconfigure_updates_options_and_does_not_reload_twice(self):
        source = (ROOT / "config_flow.py").read_text()
        step = source.split("async def async_step_reconfigure", 1)[1].split("def async_get_options_flow", 1)[0]
        self.assertIn("options[CONF_SCAN_INTERVAL]", step)
        self.assertIn("async_update_and_abort", step)
        self.assertNotIn("async_update_reload_and_abort", step)

    def test_fast_poll_does_not_set_last_update_success(self):
        source = (ROOT / "coordinator.py").read_text()
        sample = source.split("async def _async_sample_valve_outputs", 1)[1].split("def _log_valve_fast_poll_failure", 1)[0]
        self.assertNotIn("last_update_success = True", sample)
        self.assertIn("if not self.last_update_success:", sample)
