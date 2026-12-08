"""Valve-position integrator and the card's removal of the 50 % seed."""

from pathlib import Path
import json
import unittest

import sys
from importlib.util import spec_from_file_location, module_from_spec

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "danfoss_ecl110_modbus"
spec = spec_from_file_location("ecl_test_valve_estimate", COMPONENT / "valve_estimate.py")
estimate = module_from_spec(spec)
sys.modules[spec.name] = estimate
spec.loader.exec_module(estimate)


def drive(state, *, open_raw, close_raw, run_raw, sample_at):
    return estimate.step(
        state,
        open_raw=open_raw,
        close_raw=close_raw,
        run_raw=run_raw,
        sample_at=sample_at,
    )


class ValveEstimateTests(unittest.TestCase):
    def test_starts_unknown_not_at_fifty(self):
        state = estimate.ValveEstimate()
        self.assertIsNone(state.position)
        self.assertNotEqual(state.position, 50)
        source = (COMPONENT / "valve_estimate.py").read_text()
        self.assertNotIn("_valvePct", source)
        self.assertNotIn("position = 50", source)
        card = (COMPONENT / "frontend" / "ecl110-card.js").read_text()
        self.assertNotIn("_valvePct", card)
        self.assertNotIn("valveEstimate", card)
        self.assertIn("valve_position_estimate", card)
        self.assertIn("const ECL_VERSION = '0.6.4'", card)

    def test_one_poll_does_not_calibrate(self):
        state = estimate.ValveEstimate()
        state = drive(state, open_raw=0, close_raw=0, run_raw=96, sample_at=0)
        state = drive(state, open_raw=1, close_raw=0, run_raw=96, sample_at=15)
        state = drive(state, open_raw=0, close_raw=0, run_raw=96, sample_at=32)
        self.assertIsNone(state.position)
        self.assertEqual(state.open_run_s, 17)
        state = drive(state, open_raw=0, close_raw=0, run_raw=96, sample_at=47)
        self.assertEqual(state.open_run_s, 0)

    def _stroke(self, *, opening):
        """Six watched 16 s samples equal the 96 s travel time."""

        state = drive(
            estimate.ValveEstimate(),
            open_raw=1 if opening else 0,
            close_raw=0 if opening else 1,
            run_raw=96,
            sample_at=0,
        )
        for step_index in range(1, 7):
            state = drive(
                state,
                open_raw=1 if opening else 0,
                close_raw=0 if opening else 1,
                run_raw=96,
                sample_at=16 * step_index,
            )
        return state

    def test_full_open_stroke_calibrates_to_100(self):
        self.assertEqual(self._stroke(opening=True).position, 100)

    def test_full_close_stroke_calibrates_to_zero(self):
        self.assertEqual(self._stroke(opening=False).position, 0)

    def test_unwatched_gap_is_not_a_full_stroke(self):
        state = drive(estimate.ValveEstimate(), open_raw=1, close_raw=0, run_raw=96, sample_at=0)
        state = drive(state, open_raw=1, close_raw=0, run_raw=96, sample_at=96)
        self.assertIsNone(state.position)

    def test_calibrated_percent_moves_and_clamps(self):
        state = estimate.ValveEstimate(
            position=100,
            run_time_s=96,
            last_open=False,
            last_close=False,
            last_sample_at=0,
        )
        state = drive(state, open_raw=0, close_raw=1, run_raw=96, sample_at=15)
        state = drive(state, open_raw=0, close_raw=0, run_raw=96, sample_at=30)
        self.assertAlmostEqual(state.position, 100 - 100 * 15 / 96)
        state = estimate.ValveEstimate(
            position=10,
            run_time_s=96,
            last_open=False,
            last_close=True,
            last_sample_at=0,
        )
        state = drive(state, open_raw=0, close_raw=1, run_raw=96, sample_at=30)
        self.assertEqual(state.position, 0)

    def test_gap_and_restart_keep_the_percent(self):
        state = estimate.ValveEstimate(
            position=40,
            run_time_s=96,
            last_open=True,
            last_close=False,
            last_sample_at=0,
            open_run_s=30,
        )
        state = drive(state, open_raw=1, close_raw=0, run_raw=96, sample_at=61)
        self.assertEqual(state.position, 40)
        self.assertEqual(state.open_run_s, 0)
        restored = estimate.ValveEstimate(position=40, run_time_s=96)
        self.assertEqual(restored.position, 40)

    def test_unread_travel_time_uses_the_last_good_value_only(self):
        state = drive(estimate.ValveEstimate(), open_raw=1, close_raw=0, run_raw=None, sample_at=0)
        for step_index in range(1, 7):
            state = drive(
                state,
                open_raw=1,
                close_raw=0,
                run_raw=None,
                sample_at=16 * step_index,
            )
        self.assertIsNone(state.position)
        self.assertEqual(state.open_run_s, 96)
        state = drive(state, open_raw=1, close_raw=0, run_raw=96, sample_at=16 * 7)
        self.assertEqual(state.position, 100)

    def test_both_outputs_on_do_not_move(self):
        state = estimate.ValveEstimate(
            position=25,
            run_time_s=96,
            last_open=True,
            last_close=True,
            last_sample_at=0,
        )
        state = drive(state, open_raw=1, close_raw=1, run_raw=96, sample_at=15)
        self.assertEqual(state.position, 25)

    def test_same_timestamp_is_ignored(self):
        state = estimate.ValveEstimate(
            position=25,
            run_time_s=96,
            last_open=True,
            last_close=False,
            last_sample_at=5,
            open_run_s=10,
        )
        state = drive(state, open_raw=0, close_raw=1, run_raw=96, sample_at=5)
        self.assertEqual(state.position, 25)
        self.assertEqual(state.open_run_s, 10)
        self.assertTrue(state.last_open)

    def test_translations_name_the_estimate_and_outputs(self):
        for language, estimate_name, opening in (
            ("en", "Valve position (estimate)", "Valve opening"),
            ("da", "Ventilstilling (estimat)", "Ventil åbner"),
        ):
            entries = json.loads((COMPONENT / "translations" / f"{language}.json").read_text())
            self.assertEqual(
                entries["entity"]["sensor"]["valve_position_estimate"]["name"],
                estimate_name,
            )
            self.assertEqual(entries["entity"]["binary_sensor"]["valve_opening"]["name"], opening)
            self.assertIn("valve_closing", entries["entity"]["binary_sensor"])
            self.assertIn("valve_open_signal", entries["entity"]["sensor"])


if __name__ == "__main__":
    unittest.main()
