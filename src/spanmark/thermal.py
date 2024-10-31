"""Thermal actions: expansion, gradients, and restraint.

A bridge breathes with the seasons. The deck lengthens into its
joints in summer, shortens away from its bearings in winter, and
bends under the temperature difference between a sunlit surface
and a shaded soffit every single day. Movement that has nowhere
to go becomes force, so these calculations size the travel the
joints and bearings must actually provide and price the restraint
when they cannot.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import (
    require_choice,
    require_finite_range,
    require_positive,
    utilisation_state,
)

# Linear expansion coefficients per degree Celsius for the deck
# materials the register distinguishes; concrete and steel agree
# closely enough that composite decks move as one body.
EXPANSION_PER_C = {
    "steel": 12e-6,
    "concrete": 10e-6,
    "aluminium": 23e-6,
    "timber": 5e-6,
}
# Daily surface-to-soffit gradient beyond this on a concrete deck
# drives the self-equilibrating stresses that crack deck slabs
# transversely over girders, even with no traffic on them.
GRADIENT_ALERT_C = 15.0


def _coefficient(material: str) -> float:
    return EXPANSION_PER_C[require_choice(material, "material", tuple(EXPANSION_PER_C))]


def expansion_mm(material: str, length_m: float, temperature_change_c: float) -> float:
    """Free length change of a deck over a temperature swing, in mm."""
    coefficient = _coefficient(material)
    length = require_positive(length_m, "length_m", max_value=10_000.0)
    change = require_finite_range(temperature_change_c, "temperature_change_c", -80.0, 80.0)
    return round(coefficient * length * change * 1000.0, 2)


def movement_range_mm(
    material: str, length_m: float, min_temperature_c: float, max_temperature_c: float
) -> float:
    """Total travel between the coldest and hottest deck states.

    Bearings and joints are sized on this range, not on the
    movement from the installation temperature, because the deck
    will visit both extremes whatever day it was built on.
    """
    low = require_finite_range(min_temperature_c, "min_temperature_c", -60.0, 60.0)
    high = require_finite_range(max_temperature_c, "max_temperature_c", -60.0, 70.0)
    if high < low:
        raise ValidationError("max_temperature_c is below min_temperature_c")
    return expansion_mm(material, length_m, high - low)


def installation_offset_mm(
    material: str, length_m: float, installed_at_c: float, mean_temperature_c: float
) -> float:
    """Bearing preset offset so travel centres on the mean state.

    A bearing installed on a hot day sits near one end of its
    travel; presetting it by this offset at installation leaves
    equal room for the coldest contraction and hottest growth.
    """
    installed = require_finite_range(installed_at_c, "installed_at_c", -60.0, 70.0)
    mean = require_finite_range(mean_temperature_c, "mean_temperature_c", -60.0, 70.0)
    return expansion_mm(material, length_m, installed - mean)


def gradient_stress_mpa(
    *,
    elastic_modulus_gpa: float,
    material: str,
    gradient_c: float,
    restraint_factor: float,
) -> float:
    """Self-equilibrating stress from a through-depth gradient.

    The hot face wants to grow more than the cold face; the
    section holds itself back, and the resulting stress exists
    with no external load at all. The restraint factor states
    how much of the free curvature continuity prevents.
    """
    modulus = require_positive(elastic_modulus_gpa, "elastic_modulus_gpa", max_value=300.0)
    gradient = require_finite_range(gradient_c, "gradient_c", -40.0, 40.0)
    restraint = require_finite_range(restraint_factor, "restraint_factor", 0.0, 1.0)
    coefficient = _coefficient(material)
    stress = modulus * 1000.0 * coefficient * abs(gradient) * restraint / 2.0
    return round(stress, 3)


def restraint_force_kn(
    *,
    elastic_modulus_gpa: float,
    cross_section_m2: float,
    material: str,
    temperature_change_c: float,
    restraint_factor: float,
) -> float:
    """Axial force when thermal movement is partly prevented.

    A seized bearing or a joint packed with debris converts the
    season's expansion into thrust on piers and abutments; this
    is the force that cracks backwalls when movement details
    are allowed to lock up unnoticed.
    """
    modulus = require_positive(elastic_modulus_gpa, "elastic_modulus_gpa", max_value=300.0)
    area = require_positive(cross_section_m2, "cross_section_m2", max_value=500.0)
    change = require_finite_range(temperature_change_c, "temperature_change_c", -80.0, 80.0)
    restraint = require_finite_range(restraint_factor, "restraint_factor", 0.0, 1.0)
    coefficient = _coefficient(material)
    force = modulus * 1e6 * area * coefficient * abs(change) * restraint
    return round(force, 1)


def thermal_assessment(
    *,
    material: str,
    length_m: float,
    min_temperature_c: float,
    max_temperature_c: float,
    installed_at_c: float,
    joint_capacity_mm: float,
    gradient_c: float,
    elastic_modulus_gpa: float,
) -> dict[str, Any]:
    """Judge movement demand against the joint that must absorb it.

    The deck's seasonal travel, the preset the bearings needed
    on installation day, and the daily gradient stress are
    reported together because a joint that is adequate on paper
    still binds when it was set at the wrong temperature.
    """
    capacity = require_positive(joint_capacity_mm, "joint_capacity_mm", max_value=2_000.0)
    travel = movement_range_mm(material, length_m, min_temperature_c, max_temperature_c)
    mean = (min_temperature_c + max_temperature_c) / 2.0
    offset = installation_offset_mm(material, length_m, installed_at_c, mean)
    gradient = require_finite_range(gradient_c, "gradient_c", -40.0, 40.0)
    stress = gradient_stress_mpa(
        elastic_modulus_gpa=elastic_modulus_gpa,
        material=material,
        gradient_c=gradient,
        restraint_factor=0.5,
    )
    state = utilisation_state(
        travel / capacity,
        over_state="joint_capacity_exceeded",
        low_margin_state="joint_travel_high",
    )
    if state == "acceptable" and abs(gradient) > GRADIENT_ALERT_C:
        state = "gradient_alert"
    return {
        "movement_range_mm": travel,
        "joint_capacity_mm": capacity,
        "capacity_utilisation": round(travel / capacity, 3),
        "installation_offset_mm": offset,
        "gradient_stress_mpa": stress,
        "state": state,
    }
