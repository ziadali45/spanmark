"""Construction vibration beside sensitive structures.

Piling and compaction beside old masonry, hospitals,
and the bridge's own fresh concrete send ground waves
that crack plaster long before they threaten structure.
Screening peak particle velocity against distance and
frequency names whether the method or the monitoring
plan has to change.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Peak particle velocity ceiling for cosmetic-damage
# screening of ordinary buildings.
PPV_LIMIT_MM_S = 12.5


def ppv_mm_s(*, source_energy_kj: float, distance_m: float, attenuation: float) -> float:
    """Peak particle velocity at a receiver distance.

    Ground waves decay with scaled distance; doubling
    the standoff buys more protection than halving the
    hammer energy ever will.
    """
    energy = require_positive(source_energy_kj, "source_energy_kj", max_value=100_000.0)
    distance = require_positive(distance_m, "distance_m", max_value=10_000.0)
    exponent = require_finite_range(attenuation, "attenuation", 0.5, 3.0)
    scaled = distance / math.sqrt(energy)
    return round(50.0 * math.pow(scaled, -exponent), 4)


def vibration_assessment(
    *,
    source_energy_kj: float,
    distance_m: float,
    attenuation: float,
    ppv_limit_mm_s: float,
    frequency_hz: float,
    monitor_distance_m: float,
) -> dict[str, Any]:
    """Screen PPV, frequency band, and monitor placement."""
    limit = require_positive(ppv_limit_mm_s, "ppv_limit_mm_s", max_value=200.0)
    frequency = require_positive(frequency_hz, "frequency_hz", max_value=500.0)
    monitor = require_positive(monitor_distance_m, "monitor_distance_m", max_value=10_000.0)
    ppv = ppv_mm_s(
        source_energy_kj=source_energy_kj, distance_m=distance_m, attenuation=attenuation
    )
    state = first_failure_state(
        (ppv > limit, "ppv_limit_exceeded"),
        (monitor > distance_m, "monitor_beyond_receiver"),
        (frequency < 4.0 and ppv > PPV_LIMIT_MM_S / 2.0, "low_frequency_amplification"),
        ok_state="acceptable",
    )
    return state_result(state, ppv_mm_s=ppv)


def fresh_concrete_assessment(
    *,
    ppv_mm_s_value: float,
    concrete_age_hours: float,
    initial_set_hours: float,
    final_set_hours: float,
    pour_distance_m: float,
) -> dict[str, Any]:
    """Screen vibration beside freshly placed concrete.

    Concrete between initial and final set is weakest:
    vibration then breaks bond that never reforms, while
    the same PPV before initial set merely re-liquefies
    and after final set is a fatigue question instead.
    """
    ppv = require_finite_range(ppv_mm_s_value, "ppv_mm_s_value", 0.0, 500.0)
    age = require_finite_range(concrete_age_hours, "concrete_age_hours", 0.0, 1_000.0)
    initial = require_positive(initial_set_hours, "initial_set_hours", max_value=100.0)
    final = require_positive(final_set_hours, "final_set_hours", max_value=200.0)
    distance = require_positive(pour_distance_m, "pour_distance_m", max_value=10_000.0)
    vulnerable = initial <= age <= final
    state = first_failure_state(
        (final <= initial, "set_times_inverted"),
        (vulnerable and ppv > 5.0, "vibration_during_setting"),
        (age < initial and ppv > 25.0, "vibration_before_set_high"),
        (distance < 5.0 and ppv > 12.5, "source_too_close"),
        ok_state="acceptable",
    )
    return state_result(state, vulnerable_window=vulnerable)
