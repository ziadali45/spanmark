"""Seismic isolation bearings under bridge decks.

Isolation trades force for displacement: soft bearings
lengthen the period away from ground motion peaks and
damping eats energy, but the deck must have somewhere to
go. Screening isolated period, displacement demand, and
moat clearance names whether the earthquake is absorbed
or merely relocated to the abutment backwall.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_finite_range,
    require_positive,
)

# Effective damping beyond this, isolator heating and
# property variation make catalogue values unreliable.
DAMPING_LIMIT = 0.3


def isolated_period_s(*, mass_t: float, stiffness_kn_per_m: float) -> float:
    """Period of the deck on its isolation bearings.

    Stiffness is the secant stiffness at design
    displacement, not initial stiffness; lead-rubber
    bearings are far softer once the lead yields.
    """
    mass = require_positive(mass_t, "mass_t", max_value=1_000_000.0)
    stiffness = require_positive(stiffness_kn_per_m, "stiffness_kn_per_m", max_value=10_000_000.0)
    return round(2.0 * math.pi * math.sqrt(mass * 1_000.0 / (stiffness * 1_000.0)), 4)


def damping_reduction(*, damping_ratio: float) -> float:
    """Spectral reduction from effective viscous damping.

    Five percent damping is the reference spectrum; the
    reduction factor credits extra damping with sharply
    diminishing returns past twenty percent.
    """
    ratio = require_finite_range(damping_ratio, "damping_ratio", 0.0, 0.5)
    return round(math.sqrt(0.05 / max(ratio, 0.01)), 4) if ratio > 0.05 else 1.0


def isolation_assessment(
    *,
    mass_t: float,
    stiffness_kn_per_m: float,
    damping_ratio: float,
    spectral_acceleration_g: float,
    moat_clearance_mm: float,
    bearing_displacement_capacity_mm: float,
) -> dict[str, Any]:
    """Screen period shift, displacement, and clearance.

    Displacement demand is spectral acceleration times
    period squared, reduced by damping; the moat must
    swallow it without pounding the backwall.
    """
    acceleration = require_positive(
        spectral_acceleration_g, "spectral_acceleration_g", max_value=3.0
    )
    moat = require_positive(moat_clearance_mm, "moat_clearance_mm", max_value=5_000.0)
    capacity = require_positive(
        bearing_displacement_capacity_mm, "bearing_displacement_capacity_mm", max_value=5_000.0
    )
    period = isolated_period_s(mass_t=mass_t, stiffness_kn_per_m=stiffness_kn_per_m)
    reduction = damping_reduction(damping_ratio=damping_ratio)
    displacement_mm = (
        acceleration * GRAVITY_M_S2 * (period / (2.0 * math.pi)) ** 2 * reduction * 1_000.0
    )
    state = first_failure_state(
        (displacement_mm > capacity, "bearing_displacement_exceeded"),
        (displacement_mm > moat, "moat_clearance_insufficient"),
        (damping_ratio > DAMPING_LIMIT, "damping_claim_excessive"),
        ok_state="acceptable",
    )
    return {
        "isolated_period_s": period,
        "damping_reduction": reduction,
        "displacement_demand_mm": round(displacement_mm, 3),
        "state": state,
    }
