"""Drying shrinkage of deck concrete and joint movement.

A deck slab shrinks as it dries; restrained by girders and
abutments, that shrinkage cracks the slab or opens joints
wider than seals can follow. Screening estimates final
shrinkage strain and the movement each joint must absorb.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Final shrinkage beyond this microstrain cracks restrained
# slabs unless reinforcement is detailed for it.
STRAIN_ALERT_MICRO = 600.0
# Joint movement beyond this share of seal width tears the
# seal or extrudes it under traffic.
SEAL_MOVEMENT_SHARE_MAX = 0.5


def shrinkage_strain_microstrain(
    *, humidity_pct: float, thickness_mm: float, water_cement_ratio: float
) -> float:
    """Final drying shrinkage strain estimate."""
    humidity = require_finite_range(humidity_pct, "humidity_pct", 10.0, 100.0)
    thickness = require_positive(thickness_mm, "thickness_mm", max_value=5_000.0)
    ratio = require_finite_range(water_cement_ratio, "water_cement_ratio", 0.2, 1.0)
    humidity_factor = 1.0 - humidity / 150.0
    thickness_factor = 100.0 / (100.0 + thickness) + 0.5
    return round(900.0 * humidity_factor * thickness_factor * (ratio / 0.5), 2)


def shrinkage_assessment(
    *,
    humidity_pct: float,
    thickness_mm: float,
    water_cement_ratio: float,
    joint_spacing_m: float,
    seal_width_mm: float,
) -> dict[str, Any]:
    """Judge shrinkage strain against joint seal capacity."""
    strain = shrinkage_strain_microstrain(
        humidity_pct=humidity_pct,
        thickness_mm=thickness_mm,
        water_cement_ratio=water_cement_ratio,
    )
    spacing = require_positive(joint_spacing_m, "joint_spacing_m", max_value=500.0)
    seal = require_positive(seal_width_mm, "seal_width_mm", max_value=500.0)
    movement_mm = round(strain * 1e-6 * spacing * 1_000.0, 3)
    share = round(movement_mm / seal, 4)
    state = first_failure_state(
        (share > SEAL_MOVEMENT_SHARE_MAX, "seal_overstretched"),
        (strain > STRAIN_ALERT_MICRO, "shrinkage_high"),
    )
    return state_result(
        state,
        shrinkage_microstrain=strain,
        joint_movement_mm=movement_mm,
        seal_movement_share=share,
    )


def restrained_shrinkage_stress(
    *,
    shrinkage_microstrain: float,
    modulus_gpa: float,
    creep_coefficient: float,
    restraint_share: float,
    tensile_strength_mpa: float,
) -> dict[str, Any]:
    """Tensile stress where shrinkage is restrained by girders.

    Free shrinkage only moves joints; restrained shrinkage
    pulls the slab apart. Creep relaxes the stress over
    time, which is why the same strain cracks a slab cast
    against stiff girders and merely shortens one cast on
    sliding bearings. Screening compares the relaxed stress
    with tensile strength, the comparison that decides
    whether crack-control reinforcement is doing real work.
    """
    strain = require_finite_range(shrinkage_microstrain, "shrinkage_microstrain", 0.0, 3_000.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=100.0)
    creep = require_finite_range(creep_coefficient, "creep_coefficient", 0.0, 10.0)
    restraint = require_finite_range(restraint_share, "restraint_share", 0.0, 1.0)
    tensile = require_positive(tensile_strength_mpa, "tensile_strength_mpa", max_value=20.0)
    elastic_mpa = modulus * 1_000.0 * strain * 1e-6 * restraint
    relaxed_mpa = elastic_mpa / (1.0 + creep)
    state = first_failure_state(
        (relaxed_mpa > tensile, "restrained_shrinkage_cracks_slab"),
        (relaxed_mpa > 0.8 * tensile, "shrinkage_stress_near_tensile_strength"),
        (restraint > 0.8 and strain > STRAIN_ALERT_MICRO, "high_restraint_high_strain"),
        ok_state="restrained_shrinkage_workable",
    )
    return state_result(
        state,
        elastic_stress_mpa=round(elastic_mpa, 4),
        relaxed_stress_mpa=round(relaxed_mpa, 4),
        stress_to_tensile_ratio=round(relaxed_mpa / tensile, 4),
    )
