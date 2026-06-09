"""Section enlargement: concrete jackets on piers.

Enlarging a pier section adds capacity and
stiffness. Interface shear between old and new
concrete governs composite action.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive_fields


def jacketed_capacity(
    *,
    original_diameter_m: float,
    jacket_thickness_m: float,
    concrete_strength_mpa: float,
    axial_load_kn: float,
) -> dict[str, Any]:
    """Axial capacity of a concrete-jacketed circular pier.

    Area grows with diameter squared; jacket
    thickness states capacity gain against the
    original section.
    """
    require_positive_fields(
        original_diameter_m=original_diameter_m,
        jacket_thickness_m=jacket_thickness_m,
        concrete_strength_mpa=concrete_strength_mpa,
        axial_load_kn=axial_load_kn,
    )
    original_area = math.pi * original_diameter_m**2 / 4.0
    new_diameter = original_diameter_m + 2.0 * jacket_thickness_m
    new_area = math.pi * new_diameter**2 / 4.0
    capacity_kn = 0.85 * concrete_strength_mpa * new_area * 1000.0
    utilisation = axial_load_kn / capacity_kn
    if utilisation > 1.0:
        state = "jacketed_section_overstressed"
    elif utilisation > 0.8:
        state = "jacketed_section_margin_thin"
    else:
        state = "jacketed_section_adequate"
    return {
        "state": state,
        "new_diameter_m": round(new_diameter, 4),
        "area_gain_share": round(new_area / original_area - 1.0, 4),
        "axial_capacity_kn": round(capacity_kn, 4),
        "utilisation": round(utilisation, 4),
    }


def interface_shear(
    *,
    shear_force_kn: float,
    interface_perimeter_m: float,
    interface_length_m: float,
    surface_roughness_factor: float = 0.6,
) -> dict[str, Any]:
    """Interface shear stress between old and new concrete.

    Roughened interfaces transfer shear by friction
    and dowels; stress against roughness capacity
    states dowel demand.
    """
    require_positive_fields(
        shear_force_kn=shear_force_kn,
        interface_perimeter_m=interface_perimeter_m,
        interface_length_m=interface_length_m,
        surface_roughness_factor=surface_roughness_factor,
    )
    interface_area = interface_perimeter_m * interface_length_m
    shear_stress_mpa = shear_force_kn / interface_area / 1000.0
    capacity_mpa = 0.5 * surface_roughness_factor + 0.4
    utilisation = shear_stress_mpa / capacity_mpa
    if utilisation > 1.0:
        state = "interface_shear_dowels_required"
    elif utilisation > 0.8:
        state = "interface_shear_margin_thin"
    else:
        state = "interface_shear_adequate"
    return {
        "state": state,
        "interface_shear_mpa": round(shear_stress_mpa, 4),
        "utilisation": round(utilisation, 4),
    }
