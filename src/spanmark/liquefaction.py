"""Liquefaction screening for saturated approach soils.

Earthquake shaking can turn loose saturated sand into a
heavy liquid: pore pressure rises to the overburden
stress, bearing vanishes, and approach fills spread
toward the river. Screening cyclic stress against
resistance from penetration testing names whether the
ground or the structure governs seismic design.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

# Factor of safety below this against triggering is
# treated as liquefiable for foundation screening.
FACTOR_MIN = 1.25


def cyclic_stress_ratio(
    *, peak_acceleration_g: float, total_stress_kpa: float, effective_stress_kpa: float
) -> float:
    """Earthquake cyclic stress imposed on the soil layer.

    The stress ratio scales with ground acceleration and
    the total-to-effective stress ratio: shallow water
    tables raise demand while lowering resistance.
    """
    acceleration = require_positive(peak_acceleration_g, "peak_acceleration_g", max_value=2.0)
    total = require_positive(total_stress_kpa, "total_stress_kpa", max_value=10_000.0)
    effective = require_positive(effective_stress_kpa, "effective_stress_kpa", max_value=10_000.0)
    return round(0.65 * acceleration * total / effective, 4)


def liquefaction_assessment(
    *,
    peak_acceleration_g: float,
    total_stress_kpa: float,
    effective_stress_kpa: float,
    cyclic_resistance_ratio: float,
    fines_share: float,
    saturation_share: float,
    layer_depth_m: float,
) -> dict[str, Any]:
    """Screen triggering factor, saturation, and layer depth."""
    resistance = require_positive(cyclic_resistance_ratio, "cyclic_resistance_ratio", max_value=2.0)
    fines = require_share(fines_share, "fines_share")
    saturation = require_share(saturation_share, "saturation_share")
    depth = require_positive(layer_depth_m, "layer_depth_m", max_value=100.0)
    demand = cyclic_stress_ratio(
        peak_acceleration_g=peak_acceleration_g,
        total_stress_kpa=total_stress_kpa,
        effective_stress_kpa=effective_stress_kpa,
    )
    factor = resistance / demand
    state = first_failure_state(
        (saturation < 0.9, "not_saturated"),
        (factor < 1.0, "liquefaction_triggered"),
        (factor < FACTOR_MIN, "factor_of_safety_low"),
        (fines > 0.35, "fines_content_high"),
    )
    return state_result(
        state,
        cyclic_stress_ratio=demand,
        factor_of_safety=round(factor, 4),
        layer_depth_m=depth,
    )


# Lateral spreading severity by predicted displacement, metres:
# the band names the consequence for approach fills and piles.
SPREADING_BANDS = (
    (0.05, "negligible_spreading"),
    (0.3, "minor_spreading_cracking"),
    (1.0, "major_spreading_pile_bending"),
    (3.0, "severe_spreading_span_at_risk"),
)


def lateral_spreading_displacement(
    *,
    liquefied_thickness_m: float,
    ground_slope_pct: float,
    distance_to_free_face_m: float,
    peak_acceleration_g: float,
    pile_diameter_m: float,
) -> dict[str, Any]:
    """Predicted lateral spreading displacement toward a free face.

    Triggering is only half the question; the approach
    fill then moves toward the river by an amount set by
    liquefied thickness, slope, and how close the free
    face stands. Displacement against pile diameter
    states whether piles bend through it or are sheared
    by the ground they were meant to stand in.
    """
    thickness = require_positive(liquefied_thickness_m, "liquefied_thickness_m", max_value=100.0)
    slope = require_finite_range(ground_slope_pct, "ground_slope_pct", 0.0, 50.0)
    distance = require_positive(
        distance_to_free_face_m, "distance_to_free_face_m", max_value=10_000.0
    )
    acceleration = require_positive(peak_acceleration_g, "peak_acceleration_g", max_value=2.0)
    diameter = require_positive(pile_diameter_m, "pile_diameter_m", max_value=10.0)
    slope_factor = 1.0 + slope / 2.0
    proximity_factor = 1.0 if distance <= 20.0 else max(20.0 / distance, 0.1)
    displacement_m = 0.08 * thickness * slope_factor * proximity_factor * acceleration * 4.0
    band = "catastrophic_spreading"
    for limit_m, name in SPREADING_BANDS:
        if displacement_m <= limit_m:
            band = name
            break
    diameter_ratio = displacement_m / diameter
    state = first_failure_state(
        (diameter_ratio > 2.0, "spreading_shears_piles"),
        (displacement_m > 1.0, "spreading_major_mitigation_required"),
        (diameter_ratio > 0.5, "spreading_bends_piles_check_moment"),
        (displacement_m > 0.3, "spreading_minor_cracking_expected"),
        ok_state="spreading_negligible",
    )
    return state_result(
        state,
        predicted_displacement_m=round(displacement_m, 4),
        spreading_band=band,
        displacement_to_diameter_ratio=round(diameter_ratio, 4),
        slope_factor=round(slope_factor, 4),
        proximity_factor=round(proximity_factor, 4),
    )
