"""Ground anchor proof loading and creep acceptance.

An anchor holds a wing wall or slope only if its bonded
length grips the ground without creeping: proof loading
to a multiple of working load, held while displacement
is watched, separates anchors that seat from anchors
that are slowly pulling out of the hill.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Creep rate ceiling at proof load, millimetres per log
# cycle, before bond failure is judged progressive.
CREEP_LIMIT_MM = 2.0


def bond_stress_kpa(
    *, load_kn: float, borehole_diameter_mm: float, bonded_length_m: float
) -> float:
    """Average bond stress over the grouted length.

    Real bond stress peaks at the proximal end, so the
    average understates the worst of it; the margin to
    ultimate bond strength must cover the peak factor.
    """
    load = require_positive(load_kn, "load_kn", max_value=100_000.0)
    diameter = require_positive(borehole_diameter_mm, "borehole_diameter_mm", max_value=1_000.0)
    length = require_positive(bonded_length_m, "bonded_length_m", max_value=100.0)
    area_m2 = math.pi * diameter / 1_000.0 * length
    return round(load / area_m2, 3)


def elastic_extension_mm(
    *, load_kn: float, free_length_m: float, strand_area_mm2: float, modulus_gpa: float
) -> float:
    """Free-length stretch the head displacement must explain.

    Head movement beyond elastic extension plus seating
    is bond slip; movement below it means load never
    reached the bonded length at all.
    """
    load = require_positive(load_kn, "load_kn", max_value=100_000.0)
    length = require_positive(free_length_m, "free_length_m", max_value=200.0)
    area = require_positive(strand_area_mm2, "strand_area_mm2", max_value=100_000.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=300.0)
    return round(load * 1_000.0 * length * 1_000.0 / (area * modulus * 1_000.0), 4)


def anchor_test_assessment(
    *,
    working_load_kn: float,
    proof_load_kn: float,
    borehole_diameter_mm: float,
    bonded_length_m: float,
    ultimate_bond_kpa: float,
    creep_mm_per_cycle: float,
    head_displacement_mm: float,
    free_length_m: float,
    strand_area_mm2: float,
    modulus_gpa: float,
) -> dict[str, Any]:
    """Screen one anchor proof test for acceptance."""
    working = require_positive(working_load_kn, "working_load_kn", max_value=100_000.0)
    proof = require_positive(proof_load_kn, "proof_load_kn", max_value=200_000.0)
    ultimate = require_positive(ultimate_bond_kpa, "ultimate_bond_kpa", max_value=10_000.0)
    creep = require_finite_range(creep_mm_per_cycle, "creep_mm_per_cycle", 0.0, 100.0)
    displacement = require_finite_range(head_displacement_mm, "head_displacement_mm", 0.0, 1_000.0)
    stress = bond_stress_kpa(
        load_kn=proof, borehole_diameter_mm=borehole_diameter_mm, bonded_length_m=bonded_length_m
    )
    extension = elastic_extension_mm(
        load_kn=proof,
        free_length_m=free_length_m,
        strand_area_mm2=strand_area_mm2,
        modulus_gpa=modulus_gpa,
    )
    state = first_failure_state(
        (proof < 1.25 * working, "proof_load_insufficient"),
        (stress > ultimate, "bond_stress_exceeded"),
        (creep > CREEP_LIMIT_MM, "creep_rate_high"),
        (displacement < 0.8 * extension, "load_not_reaching_bond"),
        ok_state="acceptable",
    )
    return {
        "proof_ratio": round(proof / working, 3),
        "bond_stress_kpa": stress,
        "elastic_extension_mm": extension,
        "state": state,
    }
