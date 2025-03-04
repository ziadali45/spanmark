"""Elastomeric bearing pads under girder ends.

A laminated pad earns its keep by shearing: thermal movement
becomes shear strain across the rubber thickness, and the pad
pushes back with a force the substructure must take. Too much
strain delaminates shims; too little friction lets it walk.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Service shear strain beyond half the rubber thickness is
# where shim bond fatigue, not rubber strength, governs.
SHEAR_STRAIN_LIMIT = 0.5
# Average compressive stress ceiling for a steel-laminated
# pad before bulge and cover cracking accelerate.
COMPRESSIVE_STRESS_LIMIT_MPA = 11.0


def shape_factor(*, length_mm: float, width_mm: float, layer_mm: float) -> float:
    """Loaded area over force-free bulge area of one layer.

    The shape factor is why a thin wide pad is stiff in
    compression yet soft in shear: bulge area shrinks as
    layers thin, so confinement rises.
    """
    plan_length = require_positive(length_mm, "length_mm", max_value=3_000.0)
    plan_width = require_positive(width_mm, "width_mm", max_value=3_000.0)
    layer = require_positive(layer_mm, "layer_mm", max_value=100.0)
    return round(plan_length * plan_width / (2.0 * layer * (plan_length + plan_width)), 3)


def shear_force_kn(
    *, shear_modulus_mpa: float, plan_area_mm2: float, displacement_mm: float, rubber_mm: float
) -> float:
    """Horizontal force the pad returns at a stated displacement.

    Shear stiffness is modulus times area over total rubber
    thickness; every millimetre of deck movement the pad
    absorbs arrives at the pier cap as this force.
    """
    modulus = require_positive(shear_modulus_mpa, "shear_modulus_mpa", max_value=5.0)
    area = require_positive(plan_area_mm2, "plan_area_mm2", max_value=10_000_000.0)
    travel = require_finite_range(displacement_mm, "displacement_mm", 0.0, 500.0)
    rubber = require_positive(rubber_mm, "rubber_mm", max_value=500.0)
    return round(modulus * area * travel / rubber / 1_000.0, 3)


def elastomeric_assessment(
    *,
    length_mm: float,
    width_mm: float,
    layer_mm: float,
    rubber_mm: float,
    vertical_load_kn: float,
    displacement_mm: float,
    shear_modulus_mpa: float,
    friction_coefficient: float,
) -> dict[str, Any]:
    """Screen a pad against strain, stress, slip, and bulge.

    Slip is checked against friction on the vertical load,
    because an unbonded pad that shears harder than friction
    holds does not shear at all: it slides, then ratchets.
    """
    plan_length = require_positive(length_mm, "length_mm", max_value=3_000.0)
    plan_width = require_positive(width_mm, "width_mm", max_value=3_000.0)
    rubber = require_positive(rubber_mm, "rubber_mm", max_value=500.0)
    load = require_positive(vertical_load_kn, "vertical_load_kn", max_value=100_000.0)
    travel = require_finite_range(displacement_mm, "displacement_mm", 0.0, 500.0)
    friction = require_finite_range(friction_coefficient, "friction_coefficient", 0.0, 1.0)
    area = plan_length * plan_width
    strain = travel / rubber
    stress = load * 1_000.0 / area
    force = shear_force_kn(
        shear_modulus_mpa=shear_modulus_mpa,
        plan_area_mm2=area,
        displacement_mm=travel,
        rubber_mm=rubber,
    )
    friction_capacity = friction * load
    state = first_failure_state(
        (strain > SHEAR_STRAIN_LIMIT, "shear_strain_excessive"),
        (stress > COMPRESSIVE_STRESS_LIMIT_MPA, "compressive_stress_high"),
        (force > friction_capacity, "slip_risk"),
        ok_state="acceptable",
    )
    return {
        "shape_factor": shape_factor(length_mm=plan_length, width_mm=plan_width, layer_mm=layer_mm),
        "shear_strain": round(strain, 4),
        "compressive_stress_mpa": round(stress, 3),
        "shear_force_kn": force,
        "friction_capacity_kn": round(friction_capacity, 3),
        "state": state,
    }
