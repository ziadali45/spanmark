"""Seismic pounding between adjacent deck units.

Neighbouring spans vibrate out of phase and hammer each
other at the joint when the gap is smaller than their
combined displacement; parapets spall, bearings walk,
and in the worst case a span unseats. Screening required
gap against provided gap and thermal closure names
whether the joint survives its own movement.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Gap beyond this share of requirement wastes joint
# travel the bearings and seals must then accommodate.
GAP_SHARE_LIMIT = 2.0


def required_gap_mm(
    *, displacement_a_mm: float, displacement_b_mm: float, correlation: float
) -> float:
    """Gap so two units never meet, by combination rule.

    Fully correlated units move together and need only
    the difference; uncorrelated units need the
    square-root-of-sum-of-squares of both displacements.
    """
    disp_a = require_finite_range(displacement_a_mm, "displacement_a_mm", 0.0, 5_000.0)
    disp_b = require_finite_range(displacement_b_mm, "displacement_b_mm", 0.0, 5_000.0)
    rho = require_finite_range(correlation, "correlation", 0.0, 1.0)
    combined = math.sqrt(disp_a**2 + disp_b**2 - 2.0 * rho * disp_a * disp_b)
    return round(combined, 4)


def pounding_assessment(
    *,
    displacement_a_mm: float,
    displacement_b_mm: float,
    correlation: float,
    provided_gap_mm: float,
    thermal_closure_mm: float,
    seat_width_mm: float,
) -> dict[str, Any]:
    """Screen gap adequacy after thermal closure."""
    provided = require_positive(provided_gap_mm, "provided_gap_mm", max_value=5_000.0)
    closure = require_finite_range(thermal_closure_mm, "thermal_closure_mm", 0.0, 5_000.0)
    seat = require_positive(seat_width_mm, "seat_width_mm", max_value=5_000.0)
    required = required_gap_mm(
        displacement_a_mm=displacement_a_mm,
        displacement_b_mm=displacement_b_mm,
        correlation=correlation,
    )
    available = provided - closure
    state = first_failure_state(
        (available < required, "gap_insufficient_for_pounding"),
        (seat < max(displacement_a_mm, displacement_b_mm), "seat_width_insufficient"),
        (provided / required > GAP_SHARE_LIMIT if required else False, "gap_excessive"),
        ok_state="acceptable",
    )
    return {
        "required_gap_mm": required,
        "available_gap_mm": round(available, 4),
        "state": state,
    }


def bumper_assessment(
    *,
    impact_velocity_m_s: float,
    deck_mass_tonnes: float,
    bumper_stiffness_kn_mm: float,
    bumper_capacity_kn: float,
    bumper_travel_mm: float,
) -> dict[str, Any]:
    """Screen sacrificial bumper pads between deck ends.

    Where the gap cannot grow, bumpers trade impact
    force for travel: too stiff and the deck end
    spalls, too soft and the pad bottoms out into the
    pounding it was meant to prevent.
    """
    velocity = require_positive(impact_velocity_m_s, "impact_velocity_m_s", max_value=10.0)
    mass = require_positive(deck_mass_tonnes, "deck_mass_tonnes", max_value=1_000_000.0)
    stiffness = require_positive(
        bumper_stiffness_kn_mm, "bumper_stiffness_kn_mm", max_value=10_000.0
    )
    capacity = require_positive(bumper_capacity_kn, "bumper_capacity_kn", max_value=1_000_000.0)
    travel = require_positive(bumper_travel_mm, "bumper_travel_mm", max_value=5_000.0)
    energy_kj = 0.5 * mass * velocity**2
    # Stiffness is per millimetre, so energy enters as
    # kilonewton-millimetres: a kilojoule is a thousand.
    compression = (2.0 * energy_kj * 1_000.0 / stiffness) ** 0.5
    peak_force = stiffness * compression
    state = first_failure_state(
        (compression > travel, "bumper_bottoms_out"),
        (peak_force > capacity, "bumper_capacity_exceeded"),
        (peak_force / capacity > 0.85, "bumper_share_high"),
        ok_state="acceptable",
    )
    return {
        "impact_energy_kj": round(energy_kj, 4),
        "compression_mm": round(compression, 4),
        "peak_force_kn": round(peak_force, 4),
        "state": state,
    }
