"""Alarm logic: thresholds without flapping.

Scour, tilt, and strain alarms flap when readings
hover at a threshold. Hysteresis and persistence
state when an alarm truly trips and clears.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError


def alarm_episodes(
    *,
    readings: list[float],
    trip_threshold: float,
    clear_threshold: float,
    persistence: int = 3,
) -> dict[str, Any]:
    """Count alarm episodes with hysteresis and persistence.

    An episode starts after persistence readings at
    or above trip level and ends when readings fall
    to clear level; single spikes never alarm.
    """
    if clear_threshold >= trip_threshold or persistence < 1:
        raise ValidationError("clear below trip, persistence positive")
    episodes = 0
    in_alarm = False
    consecutive = 0
    peak = max(readings) if readings else 0.0
    for reading in readings:
        if in_alarm:
            if reading <= clear_threshold:
                in_alarm = False
                consecutive = 0
        elif reading >= trip_threshold:
            consecutive += 1
            if consecutive >= persistence:
                episodes += 1
                in_alarm = True
        else:
            consecutive = 0
    if episodes == 0:
        state = "no_alarm_episodes"
    elif in_alarm:
        state = "alarm_currently_active"
    else:
        state = "alarm_episodes_cleared"
    return {
        "state": state,
        "episodes": episodes,
        "currently_in_alarm": in_alarm,
        "peak_reading": round(peak, 4),
    }
