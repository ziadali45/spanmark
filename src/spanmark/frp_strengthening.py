"""FRP strengthening: bonded plates and wraps.

Fibre-reinforced polymer adds flexural and shear
capacity without weight. Debonding strain and
fire protection govern how much capacity counts.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def flexural_capacity_gain(
    *,
    frp_area_mm2: float,
    frp_modulus_gpa: float,
    debonding_strain: float,
    lever_arm_mm: float,
    existing_moment_capacity_knm: float,
) -> dict[str, Any]:
    """Added moment capacity from bonded FRP plate.

    Debonding strain caps usable FRP stress well
    below rupture; force times lever arm states the
    honest capacity gain.
    """
    require_positive_fields(
        frp_area_mm2=frp_area_mm2,
        frp_modulus_gpa=frp_modulus_gpa,
        debonding_strain=debonding_strain,
        lever_arm_mm=lever_arm_mm,
        existing_moment_capacity_knm=existing_moment_capacity_knm,
    )
    frp_stress_mpa = frp_modulus_gpa * 1000.0 * debonding_strain
    frp_force_kn = frp_area_mm2 * frp_stress_mpa / 1000.0
    added_moment = frp_force_kn * lever_arm_mm / 1000.0
    gain_share = added_moment / existing_moment_capacity_knm
    if gain_share > 0.5:
        state = "frp_gain_large_check_debonding_and_fire"
    elif gain_share > 0.2:
        state = "frp_gain_material"
    else:
        state = "frp_gain_modest"
    return {
        "state": state,
        "frp_stress_mpa": round(frp_stress_mpa, 4),
        "added_moment_knm": round(added_moment, 4),
        "capacity_gain_share": round(gain_share, 4),
    }


def confinement_gain(
    *,
    concrete_strength_mpa: float,
    wrap_thickness_mm: float,
    column_diameter_mm: float,
    frp_rupture_strain: float = 0.015,
    frp_modulus_gpa: float = 230.0,
) -> dict[str, Any]:
    """Confined concrete strength from FRP wrap.

    Lateral pressure from the wrap raises axial
    strength and ductility; thin wraps on large
    columns confine little.
    """
    require_positive_fields(
        concrete_strength_mpa=concrete_strength_mpa,
        wrap_thickness_mm=wrap_thickness_mm,
        column_diameter_mm=column_diameter_mm,
        frp_rupture_strain=frp_rupture_strain,
        frp_modulus_gpa=frp_modulus_gpa,
    )
    lateral_pressure = (
        2.0 * wrap_thickness_mm * frp_modulus_gpa * 1000.0 * frp_rupture_strain * 0.55
    ) / column_diameter_mm
    confined_strength = concrete_strength_mpa + 3.3 * lateral_pressure
    gain_share = confined_strength / concrete_strength_mpa - 1.0
    if gain_share > 0.5:
        state = "confinement_gain_large"
    elif gain_share > 0.2:
        state = "confinement_gain_material"
    else:
        state = "confinement_gain_small"
    return {
        "state": state,
        "lateral_pressure_mpa": round(lateral_pressure, 4),
        "confined_strength_mpa": round(confined_strength, 4),
        "strength_gain_share": round(gain_share, 4),
    }
