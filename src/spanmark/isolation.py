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
    natural_period_s,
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
    period = natural_period_s(mass_tonnes=mass_t, stiffness_kn_per_m=stiffness_kn_per_m)
    return round(period, 4)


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


def recentering_assessment(
    *,
    characteristic_strength_kn: float,
    post_yield_stiffness_kn_m: float,
    displacement_mm: float,
    weight_kn: float,
    residual_limit_mm: float,
) -> dict[str, Any]:
    """Screen whether isolators recenter after the event.

    Friction and lead cores leave residual displacement
    unless post-yield stiffness drags the deck home;
    a deck left offset closes joints on one side and
    overloads bearings on the other.
    """
    strength = require_positive(
        characteristic_strength_kn, "characteristic_strength_kn", max_value=1_000_000.0
    )
    stiffness = require_positive(
        post_yield_stiffness_kn_m, "post_yield_stiffness_kn_m", max_value=1_000_000.0
    )
    displacement = require_positive(displacement_mm, "displacement_mm", max_value=5_000.0)
    weight = require_positive(weight_kn, "weight_kn", max_value=10_000_000.0)
    limit = require_positive(residual_limit_mm, "residual_limit_mm", max_value=5_000.0)
    restoring = stiffness * displacement / 1_000.0
    ratio = restoring / strength
    residual = displacement * (1.0 - ratio) if ratio < 1.0 else 0.0
    state = first_failure_state(
        (strength / weight > 0.15, "characteristic_strength_high"),
        (ratio < 1.0, "recentering_insufficient"),
        (residual > limit, "residual_displacement_excessive"),
        ok_state="acceptable",
    )
    return {
        "restoring_force_kn": round(restoring, 4),
        "recentering_ratio": round(ratio, 4),
        "state": state,
    }
