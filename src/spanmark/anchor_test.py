"""Ground anchor proof loading and creep acceptance.

An anchor holds a wing wall or slope only if its bonded
length grips the ground without creeping: proof loading
to a multiple of working load, held while displacement
is watched, separates anchors that seat from anchors
that are slowly pulling out of the hill.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    cylindrical_area_m2,
    elastic_extension_mm,
    first_failure_state,
    lookup_named_row,
    require_finite_range,
    require_positive,
    state_result,
)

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
    area_m2 = cylindrical_area_m2(diameter_m=diameter / 1_000.0, length_m=length)
    return round(load / area_m2, 3)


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
    # Head movement beyond elastic extension plus seating is
    # bond slip; below it, load never reached the bond.
    extension = elastic_extension_mm(
        force_kn=proof,
        length_m=free_length_m,
        area_mm2=strand_area_mm2,
        modulus_gpa=modulus_gpa,
    )
    state = first_failure_state(
        (proof < 1.25 * working, "proof_load_insufficient"),
        (stress > ultimate, "bond_stress_exceeded"),
        (creep > CREEP_LIMIT_MM, "creep_rate_high"),
        (displacement < 0.8 * extension, "load_not_reaching_bond"),
    )
    return state_result(
        state,
        proof_ratio=round(proof / working, 3),
        bond_stress_kpa=stress,
        elastic_extension_mm=extension,
    )


# Ground type: ultimate bond strength range midpoint in
# kilopascals, and the creep factor that scales observed
# creep toward the long-term rate under sustained load.
GROUND_BOND = (
    ("weathered_rock", 800.0, 1.1),
    ("dense_gravel", 450.0, 1.3),
    ("stiff_clay", 300.0, 1.8),
    ("soft_clay", 120.0, 2.5),
    ("loose_sand", 180.0, 1.6),
)


def anchor_group_capacity(
    *,
    ground_type: str,
    anchor_count: int,
    working_load_kn: float,
    borehole_diameter_mm: float,
    bonded_length_m: float,
    spacing_m: float,
    creep_mm_per_cycle: float,
    required_total_kn: float,
) -> dict[str, Any]:
    """Group capacity of anchors in stated ground.

    Anchors too close together share the same ground and
    fail as a block; spacing against bonded length states
    the group efficiency, ground type states the bond the
    proof test must find, and creep scaled by ground
    states whether the group holds its load for decades.
    """
    count = require_positive(float(anchor_count), "anchor_count", max_value=10_000.0)
    working = require_positive(working_load_kn, "working_load_kn", max_value=100_000.0)
    spacing = require_positive(spacing_m, "spacing_m", max_value=100.0)
    creep = require_finite_range(creep_mm_per_cycle, "creep_mm_per_cycle", 0.0, 100.0)
    required = require_positive(required_total_kn, "required_total_kn", max_value=10_000_000.0)
    (_ground_name, bond_kpa, creep_factor), ground_known = lookup_named_row(
        GROUND_BOND, ground_type, 2
    )
    stress = bond_stress_kpa(
        load_kn=working, borehole_diameter_mm=borehole_diameter_mm, bonded_length_m=bonded_length_m
    )
    spacing_ratio = spacing / bonded_length_m if bonded_length_m else 0.0
    group_efficiency = min(1.0, 0.55 + 0.45 * spacing_ratio)
    group_capacity_kn = count * working * group_efficiency
    long_term_creep = creep * creep_factor
    group_verdict = first_failure_state(
        (not ground_known, "ground_type_unknown_stiff_clay_assumed"),
        (stress > bond_kpa, "working_bond_stress_over_ground_ultimate"),
        (group_capacity_kn < required, "group_capacity_below_required"),
        (long_term_creep > CREEP_LIMIT_MM, "long_term_creep_over_limit"),
        (spacing_ratio < 0.3, "anchors_too_close_block_failure_risk"),
        ok_state="anchor_group_capacity_adequate",
    )
    group_result = state_result(
        group_verdict,
        ground_type=ground_type,
        bond_stress_kpa=stress,
        ultimate_bond_kpa=bond_kpa,
        group_efficiency=round(group_efficiency, 4),
        group_capacity_kn=round(group_capacity_kn, 2),
        long_term_creep_mm=round(long_term_creep, 3),
    )
    return group_result
