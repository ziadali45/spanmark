"""Portal frame bridges: deck rigid with its legs.

Integral frames eliminate bearings and joints by
flexing legs with thermal movement. Leg stiffness,
soil restraint, and corner moments decide whether
the frame breathes or cracks.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def thermal_leg_moment(
    *,
    deck_length_m: float,
    temperature_change_c: float,
    leg_height_m: float,
    leg_inertia_m4: float,
    elastic_modulus_gpa: float = 35.0,
    thermal_coefficient_per_c: float = 12e-6,
) -> dict[str, Any]:
    """Corner moment from thermal expansion restrained by legs.

    Each leg top displaces half the deck expansion;
    fixed-base leg stiffness converts displacement to
    corner moment the haunch must carry.
    """
    require_positive_fields(
        deck_length_m=deck_length_m,
        leg_height_m=leg_height_m,
        leg_inertia_m4=leg_inertia_m4,
        elastic_modulus_gpa=elastic_modulus_gpa,
        thermal_coefficient_per_c=thermal_coefficient_per_c,
    )
    displacement_m = deck_length_m * thermal_coefficient_per_c * abs(temperature_change_c) / 2.0
    leg_stiffness = 12.0 * elastic_modulus_gpa * 1e6 * leg_inertia_m4 / leg_height_m**3
    shear_kn = leg_stiffness * displacement_m
    corner_moment = shear_kn * leg_height_m / 2.0
    if corner_moment > 5000.0:
        state = "portal_corner_moment_severe"
    elif corner_moment > 2000.0:
        state = "portal_corner_moment_material"
    else:
        state = "portal_frame_breathes"
    return {
        "state": state,
        "leg_top_displacement_mm": round(displacement_m * 1000.0, 4),
        "leg_shear_kn": round(shear_kn, 4),
        "corner_moment_knm": round(corner_moment, 4),
    }


def soil_spring_restraint(
    *,
    leg_height_m: float,
    leg_inertia_m4: float,
    soil_modulus_kn_per_m3: float,
    leg_width_m: float,
    elastic_modulus_gpa: float = 35.0,
) -> dict[str, Any]:
    """Effective leg fixity with soil spring at the base.

    Soil rotation softens the leg base, cutting
    thermal moments but adding deck displacement.
    Fixity share states how much restraint the soil
    actually provides.
    """
    require_positive_fields(
        leg_height_m=leg_height_m,
        leg_inertia_m4=leg_inertia_m4,
        soil_modulus_kn_per_m3=soil_modulus_kn_per_m3,
        leg_width_m=leg_width_m,
        elastic_modulus_gpa=elastic_modulus_gpa,
    )
    leg_rotational_stiffness = 4.0 * elastic_modulus_gpa * 1e6 * leg_inertia_m4 / leg_height_m
    soil_rotational_stiffness = soil_modulus_kn_per_m3 * leg_width_m * leg_height_m**2 / 12.0
    fixity = soil_rotational_stiffness / (soil_rotational_stiffness + leg_rotational_stiffness)
    if fixity > 0.8:
        state = "leg_base_effectively_fixed"
    elif fixity > 0.4:
        state = "leg_base_partially_restrained"
    else:
        state = "leg_base_soil_governed"
    return {
        "state": state,
        "fixity_share": round(fixity, 4),
        "leg_rotational_stiffness_knm_per_rad": round(leg_rotational_stiffness, 4),
        "soil_rotational_stiffness_knm_per_rad": round(soil_rotational_stiffness, 4),
    }
