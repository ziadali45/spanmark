"""Modular expansion joints with multiple sealed gaps.

Large movements are shared across several gaps between
centre beams, each sealed by a rubber gland that must
stay watertight from fully closed to fully open. When
support bars wear, gaps share movement unevenly, one
gland overstretches, and the joint leaks onto bearings
below. Screening movement per gap, gland strain, and
wheel impact on centre beams names the failure order.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
)

# Gland strain beyond this at full opening tears the
# rubber from its edge beams in cold weather.
GLAND_STRAIN_LIMIT = 0.6
# Gap opening beyond this drops bicycle tyres and
# startles motorcyclists into the parapet.
GAP_OPENING_LIMIT_MM = 80.0


def movement_per_gap_mm(
    *, total_movement_mm: float, gap_count: int, unevenness_factor: float
) -> float:
    """Worst gap movement with uneven sharing allowed for.

    Control springs are meant to equalise gaps; worn or
    broken springs let one gap take movement its gland
    was never moulded to survive.
    """
    total = require_positive(total_movement_mm, "total_movement_mm", max_value=2_000.0)
    gaps = require_count(gap_count, "gap_count", max_count=20)
    uneven = require_finite_range(unevenness_factor, "unevenness_factor", 1.0, 3.0)
    return round(total / gaps * uneven, 4)


def gland_strain(*, gap_opening_mm: float, gland_free_width_mm: float) -> float:
    """Rubber gland extension over its free width at opening."""
    opening = require_positive(gap_opening_mm, "gap_opening_mm", max_value=500.0)
    free = require_positive(gland_free_width_mm, "gland_free_width_mm", max_value=500.0)
    return round(opening / free, 4)


def modular_joint_assessment(
    *,
    total_movement_mm: float,
    gap_count: int,
    unevenness_factor: float,
    installed_gap_mm: float,
    gland_free_width_mm: float,
    centre_beam_span_m: float,
    wheel_load_kn: float,
    beam_capacity_kn: float,
) -> dict[str, Any]:
    """Screen a modular joint at its widest winter opening."""
    installed = require_positive(installed_gap_mm, "installed_gap_mm", max_value=500.0)
    span = require_positive(centre_beam_span_m, "centre_beam_span_m", max_value=20.0)
    wheel = require_positive(wheel_load_kn, "wheel_load_kn", max_value=500.0)
    capacity = require_positive(beam_capacity_kn, "beam_capacity_kn", max_value=5_000.0)
    per_gap = movement_per_gap_mm(
        total_movement_mm=total_movement_mm,
        gap_count=gap_count,
        unevenness_factor=unevenness_factor,
    )
    opening = installed + per_gap / 2.0
    strain = gland_strain(gap_opening_mm=opening, gland_free_width_mm=gland_free_width_mm)
    beam_load = wheel * span / 4.0
    state = first_failure_state(
        (opening > GAP_OPENING_LIMIT_MM, "gap_opening_excessive"),
        (strain > GLAND_STRAIN_LIMIT, "gland_strain_high"),
        (beam_load > capacity, "centre_beam_overloaded"),
        ok_state="acceptable",
    )
    return {
        "movement_per_gap_mm": per_gap,
        "maximum_gap_opening_mm": round(opening, 4),
        "gland_strain": strain,
        "centre_beam_moment_knm": round(beam_load, 4),
        "state": state,
    }


def plough_assessment(
    *,
    beam_height_above_deck_mm: float,
    plough_speed_kmh: float,
    impact_capacity_kn: float,
    blade_mass_kg: float,
    spring_rate_kn_mm: float,
    deflection_mm: float,
) -> dict[str, Any]:
    """Screen snowplough strikes on raised centre beams.

    A beam standing proud of the deck catches plough
    blades all winter; spring trip force and impact
    capacity decide whether the blade rides over or
    tears the beam from its supports.
    """
    height = require_finite_range(
        beam_height_above_deck_mm, "beam_height_above_deck_mm", -50.0, 100.0
    )
    speed = require_positive(plough_speed_kmh, "plough_speed_kmh", max_value=100.0)
    capacity = require_positive(impact_capacity_kn, "impact_capacity_kn", max_value=10_000.0)
    mass = require_positive(blade_mass_kg, "blade_mass_kg", max_value=10_000.0)
    spring = require_positive(spring_rate_kn_mm, "spring_rate_kn_mm", max_value=100.0)
    deflection = require_positive(deflection_mm, "deflection_mm", max_value=500.0)
    trip_force = spring * deflection
    kinetic = 0.5 * mass * (speed / 3.6) ** 2 / 1_000.0
    state = first_failure_state(
        (height > 10.0, "beam_proud_of_deck"),
        (trip_force > capacity, "trip_force_exceeds_capacity"),
        (kinetic > capacity * deflection / 1_000.0, "impact_energy_excessive"),
        ok_state="acceptable",
    )
    return {
        "trip_force_kn": round(trip_force, 4),
        "blade_kinetic_energy_kj": round(kinetic, 4),
        "state": state,
    }
