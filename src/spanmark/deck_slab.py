"""Deck slabs: the plate traffic actually drives on.

Slabs span between girders carrying wheel loads in
bending and punching shear. Thickness, reinforcement,
and cover decide cracking, fatigue, and how long
chlorides take to reach the steel.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def punching_shear(
    *,
    wheel_load_kn: float,
    slab_thickness_mm: float,
    concrete_strength_mpa: float,
    contact_length_mm: float = 400.0,
    contact_width_mm: float = 400.0,
) -> dict[str, Any]:
    """Punching shear stress around a wheel contact patch.

    A heavy wheel tries to punch a plug through the
    slab; resistance follows the perimeter at half
    depth times concrete shear strength.
    """
    require_positive_fields(
        wheel_load_kn=wheel_load_kn,
        slab_thickness_mm=slab_thickness_mm,
        concrete_strength_mpa=concrete_strength_mpa,
        contact_length_mm=contact_length_mm,
        contact_width_mm=contact_width_mm,
    )
    effective_depth = slab_thickness_mm - 40.0
    if effective_depth <= 0.0:
        raise ValidationError("slab too thin for cover and reinforcement")
    perimeter = 2.0 * (contact_length_mm + effective_depth + contact_width_mm + effective_depth)
    shear_stress = wheel_load_kn * 1000.0 / (perimeter * effective_depth)
    capacity_stress = 0.33 * concrete_strength_mpa**0.5
    utilisation = shear_stress / capacity_stress
    if utilisation > 1.0:
        state = "punching_shear_capacity_exceeded"
    elif utilisation > 0.8:
        state = "punching_shear_margin_thin"
    else:
        state = "punching_shear_adequate"
    return {
        "state": state,
        "effective_depth_mm": round(effective_depth, 4),
        "shear_perimeter_mm": round(perimeter, 4),
        "shear_stress_mpa": round(shear_stress, 4),
        "capacity_stress_mpa": round(capacity_stress, 4),
        "utilisation": round(utilisation, 4),
    }


def chloride_arrival(
    *,
    cover_mm: float,
    diffusion_coefficient_m2_per_year: float,
    surface_chloride_share: float,
    threshold_share: float = 0.4,
) -> dict[str, Any]:
    """Years for chlorides to reach reinforcement through cover.

    Diffusion time grows with cover squared; doubling
    cover quadruples the quiet years before corrosion
    starts. The estimate states whether cover alone
    protects the design life.
    """
    require_positive_fields(
        cover_mm=cover_mm,
        diffusion_coefficient_m2_per_year=diffusion_coefficient_m2_per_year,
        surface_chloride_share=surface_chloride_share,
        threshold_share=threshold_share,
    )
    if threshold_share >= surface_chloride_share:
        return {
            "state": "chloride_threshold_above_surface_level",
            "years_to_threshold": None,
        }
    import math

    ratio = threshold_share / surface_chloride_share
    inverse_error = math.sqrt(-math.log(1.0 - ratio)) if ratio < 1.0 else 2.0
    years = (cover_mm / 1000.0) ** 2 / (4.0 * diffusion_coefficient_m2_per_year * inverse_error**2)
    if years < 25.0:
        state = "chlorides_reach_steel_early"
    elif years < 75.0:
        state = "chlorides_reach_steel_within_design_life"
    else:
        state = "cover_protects_design_life"
    return {
        "state": state,
        "years_to_threshold": round(years, 4),
        "cover_mm": cover_mm,
    }
