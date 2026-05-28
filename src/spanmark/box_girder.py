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


def effective_flange_width(
    *,
    span_m: float,
    flange_width_m: float,
    web_spacing_m: float,
) -> dict[str, Any]:
    """Effective flange width after shear lag.

    Flange stress peaks over the webs and fades
    between them; short wide spans lose effective
    width. The estimate states usable compression
    flange for bending checks.
    """
    require_positive_fields(
        span_m=span_m,
        flange_width_m=flange_width_m,
        web_spacing_m=web_spacing_m,
    )
    overhang = max(0.0, (flange_width_m - web_spacing_m) / 2.0)
    lag_ratio = web_spacing_m / span_m
    reduction = 1.0 / (1.0 + 6.4 * lag_ratio**2)
    effective = web_spacing_m * reduction + 2.0 * min(overhang, span_m / 8.0)
    effective = min(effective, flange_width_m)
    if reduction < 0.7:
        state = "shear_lag_severe"
    elif reduction < 0.9:
        state = "shear_lag_material"
    else:
        state = "shear_lag_minor"
    return {
        "state": state,
        "effective_width_m": round(effective, 4),
        "reduction_factor": round(reduction, 4),
        "width_utilisation": round(effective / flange_width_m, 4),
    }
