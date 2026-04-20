"""Box girders: torsion, shear lag, and distortion.

Closed boxes carry eccentric traffic in torsion
that open girders cannot; thin walls distort and
flanges lag behind webs. Box checks state torsional
shear flow and effective flange width.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def torsional_shear_flow(
    *,
    torque_knm: float,
    box_width_m: float,
    box_depth_m: float,
    wall_thickness_mm: float,
) -> dict[str, Any]:
    """Shear flow and stress in a single-cell box under torque.

    Bredt's formula spreads torque as constant shear
    flow around the cell; thin walls see the highest
    stress and set the plate thickness.
    """
    require_positive_fields(
        box_width_m=box_width_m,
        box_depth_m=box_depth_m,
        wall_thickness_mm=wall_thickness_mm,
    )
    enclosed_area = box_width_m * box_depth_m
    shear_flow = abs(torque_knm) / (2.0 * enclosed_area)
    shear_stress = shear_flow / wall_thickness_mm
    if shear_stress > 80.0:
        state = "box_torsional_stress_high"
    elif shear_stress > 40.0:
        state = "box_torsional_stress_material"
    else:
        state = "box_torsional_stress_modest"
    return {
        "state": state,
        "enclosed_area_m2": round(enclosed_area, 4),
        "shear_flow_kn_per_m": round(shear_flow, 4),
        "shear_stress_mpa": round(shear_stress, 4),
    }
