"""Estimated position of a 3-point ECL 110 valve.

ECL Comfort 110 does not publish a valve position. Registers 4100 and 4101
are the open and close outputs. Register 11185 (menu 6186) is the motor's
full travel time. This module integrates the time those outputs stay on
between polls and divides by that travel time.

The result stays unknown until one direction has been on, without an idle
gap, for at least one full travel time. That end-stop is the calibration.
Nothing here starts at 50 %. A gap longer than ``MAX_INTEGRATION_GAP_S``
is not counted: Home Assistant was not watching, so the stroke is dropped
and a previously calibrated percent is kept.
"""

from __future__ import annotations

from dataclasses import dataclass

# One Modbus read of the two adjacent output registers. Matches the
# integration's minimum scan interval. Pulses shorter than this are still missed.
VALVE_FAST_POLL_SECONDS = 5.0
# Skip a fast read when the main poll already sampled the outputs this recently.
VALVE_FAST_POLL_MIN_GAP_S = 4.0
# Do not treat a coordinator pause, restart, or missed poll as motor runtime.
MAX_INTEGRATION_GAP_S = 60.0
VALVE_OUTPUT_SAMPLED_AT = "valve_output_sampled_at"
RUN_TIME_MIN_S = 5
RUN_TIME_MAX_S = 250


@dataclass(frozen=True, slots=True)
class ValveEstimate:
    """Integrator memory. ``position`` is None until an end-stop calibrates it."""

    position: float | None = None
    open_run_s: float = 0.0
    close_run_s: float = 0.0
    run_time_s: float | None = None
    last_open: bool | None = None
    last_close: bool | None = None
    last_sample_at: float | None = None

    @property
    def calibrated(self) -> bool:
        """Return whether an end-stop has set a percent."""

        return self.position is not None


def output_is_on(raw: int | None) -> bool | None:
    """Map a valve-output register to on/off. Any other code is unknown."""

    if raw is None:
        return None
    if raw == 1:
        return True
    if raw == 0:
        return False
    return None


def decode_run_time(raw: int | None) -> float | None:
    """Return menu 6186 in seconds when the raw value is inside 5–250."""

    if raw is None:
        return None
    if RUN_TIME_MIN_S <= int(raw) <= RUN_TIME_MAX_S:
        return float(int(raw))
    return None


def step(
    state: ValveEstimate,
    *,
    open_raw: int | None,
    close_raw: int | None,
    run_raw: int | None,
    sample_at: float,
) -> ValveEstimate:
    """Advance the estimate from one new sample of registers 4100 and 4101.

    The output observed at the previous sample is held until this sample.
    That is the time the output was on between polls. The first sample only
    arms the timer. The same timestamp is ignored.
    """

    measured = decode_run_time(run_raw)
    run_time = measured if measured is not None else state.run_time_s
    open_on = output_is_on(None if open_raw is None else int(open_raw))
    close_on = output_is_on(None if close_raw is None else int(close_raw))

    if open_on is None or close_on is None:
        return ValveEstimate(
            position=state.position,
            run_time_s=run_time,
            last_sample_at=sample_at,
        )

    if state.last_sample_at is None or state.last_open is None or state.last_close is None:
        return ValveEstimate(
            position=state.position,
            run_time_s=run_time,
            last_open=open_on,
            last_close=close_on,
            last_sample_at=sample_at,
        )

    if sample_at == state.last_sample_at:
        return ValveEstimate(
            position=state.position,
            open_run_s=state.open_run_s,
            close_run_s=state.close_run_s,
            run_time_s=run_time,
            last_open=state.last_open,
            last_close=state.last_close,
            last_sample_at=state.last_sample_at,
        )

    dt = sample_at - state.last_sample_at
    if dt <= 0 or dt > MAX_INTEGRATION_GAP_S:
        return ValveEstimate(
            position=state.position,
            run_time_s=run_time,
            last_open=open_on,
            last_close=close_on,
            last_sample_at=sample_at,
        )

    was_open = state.last_open and not state.last_close
    was_close = state.last_close and not state.last_open
    position = state.position
    open_run = state.open_run_s
    close_run = state.close_run_s

    if was_open:
        open_run += dt
        close_run = 0.0
        position = _apply_direction(
            position,
            run_time,
            open_run,
            dt,
            opening=True,
        )
    elif was_close:
        close_run += dt
        open_run = 0.0
        position = _apply_direction(
            position,
            run_time,
            close_run,
            dt,
            opening=False,
        )
    else:
        open_run = 0.0
        close_run = 0.0

    return ValveEstimate(
        position=position,
        open_run_s=open_run,
        close_run_s=close_run,
        run_time_s=run_time,
        last_open=open_on,
        last_close=close_on,
        last_sample_at=sample_at,
    )


def _apply_direction(
    position: float | None,
    run_time: float | None,
    direction_run_s: float,
    dt: float,
    *,
    opening: bool,
) -> float | None:
    """Calibrate on a full stroke, otherwise move a known percent and clamp."""

    if run_time is None:
        return position
    end = 100.0 if opening else 0.0
    if direction_run_s >= run_time:
        return end
    if position is None:
        return None
    delta = 100.0 * dt / run_time
    moved = position + delta if opening else position - delta
    return min(100.0, max(0.0, moved))
