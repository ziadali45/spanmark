"""Gusset plates at truss joints.

The plate that connects diagonal to chord failed at
I-35W because nobody had checked it as a column: the
compression diagonal pushes a strip of plate that can
buckle between fastener lines, and corrosion thins the
strip that remains. Screening Whitmore section stress,
strip buckling, and remaining thickness names whether
the joint or the members govern.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import first_failure_state, require_positive, state_result

# Remaining thickness below this share of original, section
# loss has eaten the margin the buckling check assumed.
THICKNESS_SHARE_LIMIT = 0.75


def whitmore_width_mm(*, connection_length_mm: float, last_row_width_mm: float) -> float:
    """Effective width spreading at thirty degrees each side.

    Load from the diagonal fans into the plate at thirty
    degrees from the first to last fastener row; the
    Whitmore width is the section that must carry it.
    """
    length = require_positive(connection_length_mm, "connection_length_mm", max_value=5_000.0)
    width = require_positive(last_row_width_mm, "last_row_width_mm", max_value=5_000.0)
    return round(width + 2.0 * length * math.tan(math.radians(30.0)), 3)


def strip_buckling_mpa(
    *, modulus_gpa: float, thickness_mm: float, unbraced_length_mm: float
) -> float:
    """Elastic buckling stress of the plate strip as a column.

    Radius of gyration of a rectangular strip is thickness
    over root twelve; slenderness from the longest
    unbraced diagonal path sets the critical stress.
    """
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=300.0)
    thickness = require_positive(thickness_mm, "thickness_mm", max_value=200.0)
    length = require_positive(unbraced_length_mm, "unbraced_length_mm", max_value=5_000.0)
    slenderness = length / (thickness / math.sqrt(12.0))
    return round(math.pi**2 * modulus * 1_000.0 / slenderness**2, 3)


def gusset_assessment(
    *,
    diagonal_force_kn: float,
    connection_length_mm: float,
    last_row_width_mm: float,
    thickness_mm: float,
    original_thickness_mm: float,
    modulus_gpa: float,
    unbraced_length_mm: float,
    yield_strength_mpa: float,
) -> dict[str, Any]:
    """Screen a gusset against yielding, buckling, and loss."""
    force = require_positive(diagonal_force_kn, "diagonal_force_kn", max_value=200_000.0)
    thickness = require_positive(thickness_mm, "thickness_mm", max_value=200.0)
    original = require_positive(original_thickness_mm, "original_thickness_mm", max_value=200.0)
    yield_strength = require_positive(yield_strength_mpa, "yield_strength_mpa", max_value=1_000.0)
    width = whitmore_width_mm(
        connection_length_mm=connection_length_mm, last_row_width_mm=last_row_width_mm
    )
    stress = force * 1_000.0 / (width * thickness)
    buckling = strip_buckling_mpa(
        modulus_gpa=modulus_gpa, thickness_mm=thickness, unbraced_length_mm=unbraced_length_mm
    )
    state = first_failure_state(
        (stress > yield_strength, "whitmore_yielding"),
        (stress > buckling, "strip_buckling"),
        (thickness / original < THICKNESS_SHARE_LIMIT, "section_loss_high"),
        ok_state="acceptable",
    )
    return state_result(
        state,
        whitmore_width_mm=width,
        plate_stress_mpa=round(stress, 3),
        buckling_stress_mpa=buckling,
        thickness_share=round(thickness / original, 4),
    )


def block_shear_assessment(
    *,
    tension_area_mm2: float,
    shear_area_mm2: float,
    ultimate_strength_mpa: float,
    yield_strength_mpa: float,
    applied_force_kn: float,
    edge_distance_mm: float,
    bolt_diameter_mm: float,
) -> dict[str, Any]:
    """Screen block shear tear-out at gusset connections.

    A block of plate tears along shear planes and
    ruptures across the tension plane; short edge
    distances start the tear at the first bolt hole.
    """
    tension = require_positive(tension_area_mm2, "tension_area_mm2", max_value=1_000_000.0)
    shear = require_positive(shear_area_mm2, "shear_area_mm2", max_value=1_000_000.0)
    ultimate = require_positive(ultimate_strength_mpa, "ultimate_strength_mpa", max_value=1_000.0)
    yielding = require_positive(yield_strength_mpa, "yield_strength_mpa", max_value=1_000.0)
    applied = require_positive(applied_force_kn, "applied_force_kn", max_value=200_000.0)
    edge = require_positive(edge_distance_mm, "edge_distance_mm", max_value=1_000.0)
    bolt = require_positive(bolt_diameter_mm, "bolt_diameter_mm", max_value=200.0)
    capacity = (ultimate * tension + 0.6 * yielding * shear) / 1_000.0
    state = first_failure_state(
        (applied > capacity, "block_shear_capacity_exceeded"),
        (edge < 1.5 * bolt, "edge_distance_insufficient"),
        (applied / capacity > 0.85, "block_shear_share_high"),
        ok_state="acceptable",
    )
    return state_result(state, block_shear_capacity_kn=round(capacity, 4))
