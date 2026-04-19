"""Column piers: slenderness, moments, and second-order sway.

Tall piers bend under braking, wind, and eccentric
deck load; deflection amplifies moment. Pier checks
state slenderness, moment magnification, and
whether bracing or a larger section is needed.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive_fields


def moment_magnification(
    *,
    pier_height_m: float,
    radius_of_gyration_m: float,
    axial_load_kn: float,
    first_order_moment_knm: float,
    elastic_modulus_gpa: float = 30.0,
    moment_of_inertia_m4: float = 1.0,
) -> dict[str, Any]:
    """Second-order moment magnification for a slender pier.

    Axial load acting through lateral deflection adds
    moment; magnification grows sharply as axial load
    approaches the Euler critical load.
    """
    require_positive_fields(
        pier_height_m=pier_height_m,
        radius_of_gyration_m=radius_of_gyration_m,
        axial_load_kn=axial_load_kn,
        elastic_modulus_gpa=elastic_modulus_gpa,
        moment_of_inertia_m4=moment_of_inertia_m4,
    )
    slenderness = pier_height_m / radius_of_gyration_m
    critical_load = math.pi**2 * elastic_modulus_gpa * 1e6 * moment_of_inertia_m4 / pier_height_m**2
    load_ratio = axial_load_kn / critical_load
    magnification = 1.0 / (1.0 - load_ratio) if load_ratio < 1.0 else float("inf")
    if load_ratio >= 0.5:
        state = "pier_second_order_effects_severe"
    elif slenderness > 60.0:
        state = "pier_slender_magnification_material"
    else:
        state = "pier_stocky_second_order_minor"
    return {
        "state": state,
        "slenderness_ratio": round(slenderness, 4),
        "critical_load_kn": round(critical_load, 4),
        "load_ratio": round(load_ratio, 4),
        "magnification_factor": round(magnification, 4),
        "design_moment_knm": round(first_order_moment_knm * magnification, 4),
    }
