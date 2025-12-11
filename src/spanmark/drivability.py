"""Pile drivability and hammer selection.

A pile must reach bearing without shattering: hammer
energy against soil resistance sets blow count, and
driving stress peaks where impedance changes. Screening
blow count, driving stress, and refusal names whether
the hammer is a tool or a demolition device.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_pile_length_m,
    require_positive,
    require_share,
    state_result,
)

# Blow count beyond this per metre is practical refusal:
# progress stops and pile damage starts.
REFUSAL_BLOWS_PER_M = 250.0


def blow_count_per_m(
    *, hammer_energy_kj: float, efficiency: float, soil_resistance_kn: float
) -> float:
    """Blows to advance one metre against soil resistance.

    Energy per blow divided by resistance is set per
    blow; its reciprocal is the blow count the driving
    record will show if the soil model is honest.
    """
    energy = require_positive(hammer_energy_kj, "hammer_energy_kj", max_value=10_000.0)
    eff = require_share(efficiency, "efficiency")
    resistance = require_positive(soil_resistance_kn, "soil_resistance_kn", max_value=100_000.0)
    set_per_blow_m = energy * eff / resistance
    return round(1.0 / set_per_blow_m, 4) if set_per_blow_m else 9999.0


def drivability_assessment(
    *,
    hammer_energy_kj: float,
    efficiency: float,
    soil_resistance_kn: float,
    driving_stress_mpa: float,
    stress_limit_mpa: float,
    pile_length_m: float,
    driven_depth_m: float,
) -> dict[str, Any]:
    """Screen blow count, driving stress, and depth reached."""
    stress = require_positive(driving_stress_mpa, "driving_stress_mpa", max_value=1_000.0)
    limit = require_positive(stress_limit_mpa, "stress_limit_mpa", max_value=1_000.0)
    length = require_pile_length_m(pile_length_m)
    driven = require_finite_range(driven_depth_m, "driven_depth_m", 0.0, 200.0)
    blows = blow_count_per_m(
        hammer_energy_kj=hammer_energy_kj,
        efficiency=efficiency,
        soil_resistance_kn=soil_resistance_kn,
    )
    state = first_failure_state(
        (stress > limit, "driving_stress_exceeded"),
        (blows > REFUSAL_BLOWS_PER_M, "practical_refusal"),
        (driven < length, "pile_not_at_depth"),
    )
    return state_result(state, blow_count_per_m=blows)


def pile_setup_capacity(
    *,
    initial_capacity_kn: float,
    setup_factor_per_log_cycle: float,
    days_since_driving: float,
    required_capacity_kn: float,
) -> dict[str, Any]:
    """Capacity a pile gains as the soil sets up after driving.

    End-of-driving resistance understates a pile in clay:
    pore pressures dissipate and capacity grows with the
    logarithm of time. Screening states the setup capacity
    at the stated age against what the design requires, so
    a restrike test is scheduled when it can prove the
    gain rather than merely repeat the driving record.
    """
    initial = require_positive(initial_capacity_kn, "initial_capacity_kn", max_value=100_000.0)
    setup = require_finite_range(setup_factor_per_log_cycle, "setup_factor_per_log_cycle", 0.0, 2.0)
    days = require_positive(days_since_driving, "days_since_driving", max_value=36_500.0)
    required = require_positive(required_capacity_kn, "required_capacity_kn", max_value=100_000.0)
    capacity = initial * (1.0 + setup * math.log10(days)) if days > 1.0 else initial
    state = first_failure_state(
        (capacity < required, "setup_capacity_still_short"),
        (days < 7.0 and capacity < 1.2 * required, "restrike_too_early_to_prove_setup"),
        (capacity < 1.1 * required, "setup_margin_thin"),
        ok_state="setup_capacity_adequate",
    )
    return state_result(
        state,
        setup_capacity_kn=round(capacity, 3),
        capacity_gain_share=round(capacity / initial - 1.0, 4),
        capacity_to_required_ratio=round(capacity / required, 4),
    )
