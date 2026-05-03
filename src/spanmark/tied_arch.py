"""Tied arches: thrust carried by the deck tie.

The tie beam absorbs arch thrust so foundations see
vertical load only. Tie elongation, hanger layout,
and rib buckling out of plane govern the system.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def tie_elongation(
    *,
    tie_force_kn: float,
    tie_length_m: float,
    tie_area_mm2: float,
    elastic_modulus_gpa: float = 200.0,
) -> dict[str, Any]:
    """Tie stretch and resulting arch spread.

    The tie stretches under thrust, letting arch feet
    spread and crown drop. Elongation states whether
    camber and hanger lengths still fit.
    """
    require_positive_fields(
        tie_force_kn=tie_force_kn,
        tie_length_m=tie_length_m,
        tie_area_mm2=tie_area_mm2,
        elastic_modulus_gpa=elastic_modulus_gpa,
    )
    stress_mpa = tie_force_kn * 1000.0 / tie_area_mm2
    strain = stress_mpa / (elastic_modulus_gpa * 1000.0)
    elongation_mm = strain * tie_length_m * 1000.0
    if stress_mpa > 250.0:
        state = "tie_stress_high"
    elif elongation_mm > 100.0:
        state = "tie_elongation_large"
    else:
        state = "tie_ordinary"
    return {
        "state": state,
        "tie_stress_mpa": round(stress_mpa, 4),
        "elongation_mm": round(elongation_mm, 4),
        "spread_per_side_mm": round(elongation_mm / 2.0, 4),
    }
