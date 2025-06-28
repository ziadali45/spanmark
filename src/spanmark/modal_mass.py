"""Modal mass and pedestrian comfort on footbridges.

A light footbridge answers footsteps when its vertical
frequency sits in the walking band and modal mass is low.
Screening estimates peak acceleration under a crowd and
compares it with comfort limits.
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

# Walking frequency band, hertz, where pedestrians can
# synchronise with deck motion.
WALKING_LOW_HZ = 1.6
WALKING_HIGH_HZ = 2.4
COMFORT_LIMIT_M_S2 = 0.7


def modal_mass_assessment(
    *,
    natural_hz: float,
    modal_mass_kg: float,
    log_decrement: float,
    crowd_count: float,
) -> dict[str, Any]:
    """Judge pedestrian-induced acceleration on one span."""
    frequency = require_positive(natural_hz, "natural_hz", max_value=20.0)
    mass = require_positive(modal_mass_kg, "modal_mass_kg", max_value=10_000_000.0)
    damping = require_finite_range(log_decrement, "log_decrement", 0.001, 2.0)
    crowd = require_positive(crowd_count, "crowd_count", max_value=100_000.0)
    force_per_person_n = 280.0
    effective = math.sqrt(crowd)
    acceleration = round(
        effective * force_per_person_n / (2.0 * damping / (2.0 * math.pi) * mass), 4
    )
    in_band = WALKING_LOW_HZ <= frequency <= WALKING_HIGH_HZ
    state = first_failure_state(
        (in_band and acceleration > COMFORT_LIMIT_M_S2, "comfort_exceeded"),
        (in_band and damping < 0.02, "synchronisation_risk"),
        (in_band, "frequency_in_walking_band"),
    )
    return state_result(
        state,
        natural_hz=frequency,
        in_walking_band=in_band,
        peak_acceleration_m_s2=acceleration,
    )
