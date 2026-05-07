"""Stress ribbon bridges: a catenary you can walk on.

A prestressed concrete ribbon hangs between
abutments; stiffness comes from tension and sag.
Sag ratio, live deflection, and abutment thrust
govern the form.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def ribbon_tension(
    *,
    span_m: float,
    sag_m: float,
    deck_load_kn_per_m: float,
    ribbon_area_m2: float,
) -> dict[str, Any]:
    """Horizontal tension and stress in a stress ribbon.

    Parabolic cable equation with ribbon self-weight
    in the load; shallow sag multiplies tension and
    abutment demand.
    """
    require_positive_fields(
        span_m=span_m,
        sag_m=sag_m,
        deck_load_kn_per_m=deck_load_kn_per_m,
        ribbon_area_m2=ribbon_area_m2,
    )
    horizontal = deck_load_kn_per_m * span_m**2 / (8.0 * sag_m)
    vertical = deck_load_kn_per_m * span_m / 2.0
    tension = (horizontal**2 + vertical**2) ** 0.5
    stress_mpa = tension / (ribbon_area_m2 * 1000.0)
    sag_ratio = sag_m / span_m
    if sag_ratio < 0.02:
        state = "ribbon_sag_very_shallow"
    elif stress_mpa > 15.0:
        state = "ribbon_stress_high"
    else:
        state = "ribbon_proportions_ordinary"
    return {
        "state": state,
        "horizontal_tension_kn": round(horizontal, 4),
        "max_tension_kn": round(tension, 4),
        "ribbon_stress_mpa": round(stress_mpa, 4),
        "sag_ratio": round(sag_ratio, 4),
    }


def live_load_deflection(
    *,
    span_m: float,
    sag_m: float,
    dead_load_kn_per_m: float,
    live_load_kn_per_m: float,
) -> dict[str, Any]:
    """Midspan deflection when live load deepens the sag.

    Added load stretches the ribbon and deepens sag;
    deflection ratio states pedestrian comfort and
    drainage reversal risk.
    """
    require_positive_fields(
        span_m=span_m,
        sag_m=sag_m,
        dead_load_kn_per_m=dead_load_kn_per_m,
        live_load_kn_per_m=live_load_kn_per_m,
    )
    load_ratio = live_load_kn_per_m / dead_load_kn_per_m
    deflection_m = sag_m * load_ratio / (1.0 + load_ratio) * 0.5
    deflection_ratio = deflection_m / span_m
    if deflection_ratio > 1.0 / 200.0:
        state = "ribbon_deflection_lively"
    elif deflection_ratio > 1.0 / 400.0:
        state = "ribbon_deflection_noticeable"
    else:
        state = "ribbon_deflection_firm"
    return {
        "state": state,
        "midspan_deflection_mm": round(deflection_m * 1000.0, 4),
        "deflection_ratio": round(deflection_ratio, 6),
        "live_dead_ratio": round(load_ratio, 4),
    }
