"""Bridge towers: pylons under unbalanced stay load.

Towers carry stay vertical components in compression
and bend when live load unbalances the spans.
Back-stay anchoring, tower stiffness, and saddle
friction decide deflection at deck level.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def tower_deflection(
    *,
    unbalanced_force_kn: float,
    tower_height_m: float,
    tower_inertia_m4: float,
    elastic_modulus_gpa: float = 35.0,
) -> dict[str, Any]:
    """Tower top deflection under unbalanced horizontal load.

    Live load on one span pulls the tower toward it;
    cantilever deflection states deck displacement
    and stay force redistribution.
    """
    require_positive_fields(
        tower_height_m=tower_height_m,
        tower_inertia_m4=tower_inertia_m4,
        elastic_modulus_gpa=elastic_modulus_gpa,
    )
    stiffness = 3.0 * elastic_modulus_gpa * 1e6 * tower_inertia_m4 / tower_height_m**3
    deflection_m = abs(unbalanced_force_kn) / stiffness
    drift_ratio = deflection_m / tower_height_m
    if drift_ratio > 0.01:
        state = "tower_deflection_excessive"
    elif drift_ratio > 0.005:
        state = "tower_deflection_material"
    else:
        state = "tower_deflection_modest"
    return {
        "state": state,
        "tower_stiffness_kn_per_m": round(stiffness, 4),
        "top_deflection_mm": round(deflection_m * 1000.0, 4),
        "drift_ratio": round(drift_ratio, 6),
    }
