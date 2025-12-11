"""Cable saddles at suspension and extradosed towers.

Main cables pass over tower saddles that must grip
enough to stop sliding under unbalanced live load yet
not crush strands at the contact. Screening friction
capacity, contact pressure, and slip margin names
whether the saddle holds the cable or saws it.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    bend_resultant,
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Slip margin below this factor invites cable movement
# under the first asymmetric traffic jam.
SLIP_FACTOR_MIN = 1.5


def friction_capacity_kn(
    *, cable_tension_kn: float, friction_coefficient: float, wrap_angle_deg: float
) -> float:
    """Capstan friction capacity over the saddle wrap.

    Normal force grows with tension and wrap angle; the
    capstan relation credits friction along the whole
    contact arc, not just at the tangent points.
    """
    tension = require_positive(cable_tension_kn, "cable_tension_kn", max_value=1_000_000.0)
    coefficient = require_finite_range(friction_coefficient, "friction_coefficient", 0.0, 1.0)
    angle = require_finite_range(wrap_angle_deg, "wrap_angle_deg", 0.0, 180.0)
    return round(tension * (math.exp(coefficient * math.radians(angle)) - 1.0), 4)


def saddle_assessment(
    *,
    cable_tension_kn: float,
    friction_coefficient: float,
    wrap_angle_deg: float,
    unbalanced_load_kn: float,
    contact_pressure_mpa: float,
    pressure_limit_mpa: float,
) -> dict[str, Any]:
    """Screen slip factor and strand contact pressure."""
    unbalanced = require_positive(unbalanced_load_kn, "unbalanced_load_kn", max_value=1_000_000.0)
    pressure = require_positive(contact_pressure_mpa, "contact_pressure_mpa", max_value=1_000.0)
    limit = require_positive(pressure_limit_mpa, "pressure_limit_mpa", max_value=1_000.0)
    capacity = friction_capacity_kn(
        cable_tension_kn=cable_tension_kn,
        friction_coefficient=friction_coefficient,
        wrap_angle_deg=wrap_angle_deg,
    )
    factor = capacity / unbalanced
    state = first_failure_state(
        (pressure > limit, "contact_pressure_exceeded"),
        (factor < 1.0, "cable_slip_expected"),
        (factor < SLIP_FACTOR_MIN, "slip_factor_low"),
    )
    return state_result(state, friction_capacity_kn=capacity, slip_factor=round(factor, 4))


def deviator_assessment(
    *,
    tendon_force_kn: float,
    deviation_angle_deg: float,
    deviator_capacity_kn: float,
    saddle_radius_m: float,
    tendon_diameter_mm: float,
) -> dict[str, Any]:
    """Screen external tendon deviators inside box girders.

    Deviators bend tendons to follow the moment diagram;
    the radial force they collect must enter the web
    without bursting it, and the bend radius must not
    kink strands against the saddle.
    """
    force = require_positive(tendon_force_kn, "tendon_force_kn", max_value=1_000_000.0)
    angle = require_finite_range(deviation_angle_deg, "deviation_angle_deg", 0.0, 90.0)
    capacity = require_positive(deviator_capacity_kn, "deviator_capacity_kn", max_value=1_000_000.0)
    radius = require_positive(saddle_radius_m, "saddle_radius_m", max_value=100.0)
    diameter = require_positive(tendon_diameter_mm, "tendon_diameter_mm", max_value=1_000.0)
    radial = bend_resultant(force, angle)
    radius_ratio = radius * 1_000.0 / diameter
    state = first_failure_state(
        (radial > capacity, "deviator_capacity_exceeded"),
        (radius_ratio < 20.0, "bend_radius_too_tight"),
        (radial / capacity > 0.85, "deviator_share_high"),
    )
    return state_result(
        state, radial_force_kn=round(radial, 4), radius_ratio=round(radius_ratio, 4)
    )


def strand_bending_at_saddle(
    *,
    wire_diameter_mm: float,
    saddle_radius_mm: float,
    tensile_stress_mpa: float,
    wire_strength_mpa: float,
    elastic_modulus_gpa: float,
) -> dict[str, Any]:
    """Combined tensile and bending stress in a wire over a saddle.

    A wire bent over the saddle carries its tensile stress
    plus a bending stress set by wire diameter over saddle
    radius. Tight saddles tax the outer wires exactly
    where contact pressure also peaks, so the sum — not
    the catalogue tensile stress — is what the wire feels.
    """
    diameter = require_positive(wire_diameter_mm, "wire_diameter_mm", max_value=100.0)
    radius = require_positive(saddle_radius_mm, "saddle_radius_mm", max_value=100_000.0)
    tensile = require_finite_range(tensile_stress_mpa, "tensile_stress_mpa", 0.0, 3_000.0)
    strength = require_positive(wire_strength_mpa, "wire_strength_mpa", max_value=3_000.0)
    modulus = require_positive(elastic_modulus_gpa, "elastic_modulus_gpa", max_value=500.0)
    bending = modulus * 1_000.0 * diameter / (2.0 * radius)
    combined = tensile + bending
    state = first_failure_state(
        (combined > strength, "combined_stress_beyond_wire_strength"),
        (bending > 0.25 * strength, "saddle_radius_taxes_wires"),
        (combined > 0.85 * strength, "combined_stress_margin_thin"),
        ok_state="strand_bending_workable",
    )
    return state_result(
        state,
        bending_stress_mpa=round(bending, 3),
        combined_stress_mpa=round(combined, 3),
        utilisation=round(combined / strength, 4),
    )
