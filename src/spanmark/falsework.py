"""Falsework towers carrying wet concrete to the ground.

Temporary works fail more often than permanent ones: a leg
settles, a brace is left out for access, and the pour load
finds the eccentricity the average leg load assumed away.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
)

# Slenderness beyond this, a scaffold leg's capacity is
# governed by imperfections no site inspection measures.
SLENDERNESS_LIMIT = 180.0
# Foundation pressure ceiling for compacted granular fill
# under a sole plate, before settlement tilts the tower.
BEARING_PRESSURE_LIMIT_KPA = 150.0


def leg_load_kn(*, total_load_kn: float, leg_count: int, eccentricity_factor: float) -> float:
    """Worst leg load; the factor states expected unevenness."""
    total = require_positive(total_load_kn, "total_load_kn", max_value=1_000_000.0)
    legs = require_count(leg_count, "leg_count", max_count=10_000)
    uneven = require_finite_range(eccentricity_factor, "eccentricity_factor", 1.0, 3.0)
    return round(total / legs * uneven, 3)


def euler_capacity_kn(
    *, modulus_gpa: float, inertia_mm4: float, effective_length_mm: float
) -> float:
    """Elastic buckling load of one leg between brace points.

    The effective length is the unbraced length the site
    actually built, not the drawing's brace spacing: a
    missing brace doubles it and quarters the capacity.
    """
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=300.0)
    inertia = require_positive(inertia_mm4, "inertia_mm4", max_value=1_000_000_000.0)
    length = require_positive(effective_length_mm, "effective_length_mm", max_value=50_000.0)
    return round(math.pi**2 * modulus * 1_000.0 * inertia / length**2 / 1_000.0, 3)


def falsework_assessment(
    *,
    total_load_kn: float,
    leg_count: int,
    eccentricity_factor: float,
    leg_capacity_kn: float,
    modulus_gpa: float,
    inertia_mm4: float,
    effective_length_mm: float,
    radius_of_gyration_mm: float,
    sole_plate_area_m2: float,
) -> dict[str, Any]:
    """Screen a falsework tower leg by leg and at the ground.

    The governing capacity is the smaller of the leg's
    stated squash capacity and its buckling load, because
    a slender leg never reaches the catalogue number.
    """
    stated = require_positive(leg_capacity_kn, "leg_capacity_kn", max_value=100_000.0)
    radius = require_positive(radius_of_gyration_mm, "radius_of_gyration_mm", max_value=1_000.0)
    plate = require_positive(sole_plate_area_m2, "sole_plate_area_m2", max_value=100.0)
    worst = leg_load_kn(
        total_load_kn=total_load_kn,
        leg_count=leg_count,
        eccentricity_factor=eccentricity_factor,
    )
    buckling = euler_capacity_kn(
        modulus_gpa=modulus_gpa,
        inertia_mm4=inertia_mm4,
        effective_length_mm=effective_length_mm,
    )
    governing = min(stated, buckling)
    slenderness = effective_length_mm / radius
    pressure = worst / plate
    state = first_failure_state(
        (worst > governing, "leg_overloaded"),
        (slenderness > SLENDERNESS_LIMIT, "leg_too_slender"),
        (pressure > BEARING_PRESSURE_LIMIT_KPA, "foundation_pressure_high"),
        ok_state="acceptable",
    )
    return {
        "worst_leg_load_kn": worst,
        "buckling_capacity_kn": buckling,
        "governing_capacity_kn": round(governing, 3),
        "slenderness": round(slenderness, 2),
        "foundation_pressure_kpa": round(pressure, 3),
        "state": state,
    }
