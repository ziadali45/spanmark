"""Truss members: chords, diagonals, and buckling length.

Trusses carry load axially through triangulated
members. Compression chords buckle between panel
points, diagonals alternate tension and compression
under moving load, and gusset connections decide
whether member capacity is ever reached.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError


def buckling_capacity(
    *,
    member_length_m: float,
    radius_of_gyration_mm: float,
    cross_section_mm2: float,
    yield_strength_mpa: float = 355.0,
    effective_length_factor: float = 1.0,
) -> dict[str, Any]:
    """Compression capacity reduced by slenderness.

    Euler buckling caps stress for slender members
    long before yield; the reduction curve blends
    squash load and Euler load by slenderness ratio.
    """
    for name, value in (
        ("member_length_m", member_length_m),
        ("radius_of_gyration_mm", radius_of_gyration_mm),
        ("cross_section_mm2", cross_section_mm2),
        ("yield_strength_mpa", yield_strength_mpa),
        ("effective_length_factor", effective_length_factor),
    ):
        if value <= 0.0:
            raise ValidationError(f"{name} must be positive")
    slenderness = effective_length_factor * member_length_m * 1000.0 / radius_of_gyration_mm
    euler_stress = math.pi**2 * 210_000.0 / slenderness**2
    critical_stress = min(yield_strength_mpa, euler_stress)
    capacity_kn = critical_stress * cross_section_mm2 / 1000.0
    if slenderness > 180.0:
        state = "member_too_slender_for_compression"
    elif slenderness > 120.0:
        state = "member_slender_buckling_governs"
    else:
        state = "member_stocky_yield_governs"
    return {
        "state": state,
        "slenderness_ratio": round(slenderness, 4),
        "euler_stress_mpa": round(euler_stress, 4),
        "critical_stress_mpa": round(critical_stress, 4),
        "buckling_capacity_kn": round(capacity_kn, 4),
    }


def diagonal_force(
    *,
    panel_shear_kn: float,
    diagonal_angle_deg: float,
    diagonal_capacity_kn: float,
) -> dict[str, Any]:
    """Diagonal axial force from panel shear.

    Panel shear resolves into diagonal tension or
    compression by the sine of its angle; shallow
    diagonals carry multiples of the shear they
    transfer.
    """
    if not 0.0 < diagonal_angle_deg < 90.0:
        raise ValidationError("diagonal angle must be in (0, 90)")
    if diagonal_capacity_kn <= 0.0:
        raise ValidationError("diagonal capacity must be positive")
    force = panel_shear_kn / math.sin(math.radians(diagonal_angle_deg))
    utilisation = abs(force) / diagonal_capacity_kn
    if utilisation > 1.0:
        state = "diagonal_overstressed"
    elif diagonal_angle_deg < 30.0:
        state = "diagonal_angle_shallow_inefficient"
    else:
        state = "diagonal_adequate"
    return {
        "state": state,
        "diagonal_force_kn": round(force, 4),
        "utilisation": round(utilisation, 4),
        "force_multiplier": round(1.0 / math.sin(math.radians(diagonal_angle_deg)), 4),
    }
