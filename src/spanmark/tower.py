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


def backstay_anchor_force(
    *,
    main_span_load_kn: float,
    backstay_angle_deg: float,
    tower_height_m: float,
    anchor_distance_m: float,
) -> dict[str, Any]:
    """Back-stay force anchoring the tower against main span pull.

    The back stay must balance horizontal pull from
    the main span; flat angles multiply force and
    anchorage demand at the abutment.
    """
    require_positive_fields(
        main_span_load_kn=main_span_load_kn,
        tower_height_m=tower_height_m,
        anchor_distance_m=anchor_distance_m,
    )
    import math

    from spanmark.errors import ValidationError

    if not 0.0 < backstay_angle_deg < 90.0:
        raise ValidationError("backstay angle must be in (0, 90)")
    horizontal_pull = main_span_load_kn
    backstay_force = horizontal_pull / math.cos(math.radians(backstay_angle_deg))
    uplift = backstay_force * math.sin(math.radians(backstay_angle_deg))
    geometry_angle = math.degrees(math.atan2(tower_height_m, anchor_distance_m))
    if backstay_angle_deg < 20.0:
        state = "backstay_flat_anchor_demand_high"
    else:
        state = "backstay_geometry_ordinary"
    return {
        "state": state,
        "backstay_force_kn": round(backstay_force, 4),
        "anchor_uplift_kn": round(uplift, 4),
        "geometry_angle_deg": round(geometry_angle, 4),
    }
