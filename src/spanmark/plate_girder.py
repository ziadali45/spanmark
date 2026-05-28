"""Plate girders: webs, flanges, and stiffeners.

Deep thin webs buckle in shear unless stiffened;
flanges carry bending as a couple. Plate girder
checks state web slenderness, shear buckling, and
stiffener spacing for the panel.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive_fields


def web_shear_buckling(
    *,
    web_depth_mm: float,
    web_thickness_mm: float,
    stiffener_spacing_mm: float,
    shear_force_kn: float,
    yield_strength_mpa: float = 355.0,
) -> dict[str, Any]:
    """Elastic shear buckling of a stiffened web panel.

    Buckling stress follows panel aspect ratio; close
    stiffeners raise capacity toward shear yield.
    Utilisation states whether spacing suffices.
    """
    require_positive_fields(
        web_depth_mm=web_depth_mm,
        web_thickness_mm=web_thickness_mm,
        stiffener_spacing_mm=stiffener_spacing_mm,
        shear_force_kn=shear_force_kn,
        yield_strength_mpa=yield_strength_mpa,
    )
    aspect = stiffener_spacing_mm / web_depth_mm
    buckling_coefficient = 5.34 + 4.0 / aspect**2 if aspect >= 1.0 else 4.0 + 5.34 / aspect**2
    slenderness = web_depth_mm / web_thickness_mm
    critical_stress = buckling_coefficient * 190_000.0 / slenderness**2
    shear_yield = yield_strength_mpa / math.sqrt(3.0)
    capacity_stress = min(critical_stress, shear_yield)
    applied_stress = shear_force_kn * 1000.0 / (web_depth_mm * web_thickness_mm)
    utilisation = applied_stress / capacity_stress
    if utilisation > 1.0:
        state = "web_shear_buckling_capacity_exceeded"
    elif utilisation > 0.85:
        state = "web_shear_margin_thin"
    else:
        state = "web_shear_adequate"
    return {
        "state": state,
        "web_slenderness": round(slenderness, 4),
        "critical_stress_mpa": round(critical_stress, 4),
        "applied_stress_mpa": round(applied_stress, 4),
        "utilisation": round(utilisation, 4),
    }


def flange_couple(
    *,
    bending_moment_knm: float,
    girder_depth_mm: float,
    flange_width_mm: float,
    flange_thickness_mm: float,
    yield_strength_mpa: float = 355.0,
) -> dict[str, Any]:
    """Flange force and stress from the bending couple.

    Moment resolves into equal flange forces separated
    by girder depth; flange area states stress and
    whether a thicker flange or deeper girder pays.
    """
    require_positive_fields(
        girder_depth_mm=girder_depth_mm,
        flange_width_mm=flange_width_mm,
        flange_thickness_mm=flange_thickness_mm,
        yield_strength_mpa=yield_strength_mpa,
    )
    lever_arm_m = (girder_depth_mm - flange_thickness_mm) / 1000.0
    flange_force = abs(bending_moment_knm) / lever_arm_m
    flange_area = flange_width_mm * flange_thickness_mm
    flange_stress = flange_force * 1000.0 / flange_area
    utilisation = flange_stress / yield_strength_mpa
    if utilisation > 1.0:
        state = "flange_yield_exceeded"
    elif utilisation > 0.85:
        state = "flange_stress_high"
    else:
        state = "flange_stress_adequate"
    return {
        "state": state,
        "flange_force_kn": round(flange_force, 4),
        "flange_stress_mpa": round(flange_stress, 4),
        "utilisation": round(utilisation, 4),
    }
