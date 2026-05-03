"""Extradosed bridges: stays as external prestress.

Low towers and stiff decks share load between
girder bending and stay tension. Stay stress range
stays small enough for prestressing details.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def stay_stress_range(
    *,
    live_load_stay_force_kn: float,
    stay_area_mm2: float,
    dead_load_stay_force_kn: float,
) -> dict[str, Any]:
    """Stay stress range under live load for extradosed detail.

    Extradosed stays are allowed prestressing anchor
    details only while live stress range stays low;
    beyond that they are cable stays with fatigue
    details to match.
    """
    require_positive_fields(
        live_load_stay_force_kn=live_load_stay_force_kn,
        stay_area_mm2=stay_area_mm2,
        dead_load_stay_force_kn=dead_load_stay_force_kn,
    )
    stress_range = live_load_stay_force_kn * 1000.0 / stay_area_mm2
    max_stress = (dead_load_stay_force_kn + live_load_stay_force_kn) * 1000.0 / stay_area_mm2
    if stress_range > 80.0:
        state = "stay_range_needs_cable_stay_detail"
    elif stress_range > 50.0:
        state = "stay_range_borderline_extradosed"
    else:
        state = "stay_range_extradosed_detail_ok"
    return {
        "state": state,
        "stress_range_mpa": round(stress_range, 4),
        "max_stress_mpa": round(max_stress, 4),
    }


def tower_height_ratio(
    *,
    tower_height_above_deck_m: float,
    main_span_m: float,
    stay_angle_deg: float,
) -> dict[str, Any]:
    """Tower height ratio classifying extradosed geometry.

    Extradosed towers run a tenth to a fifteenth of
    span; taller towers behave as cable-stayed with
    flatter stays and larger stress ranges.
    """
    require_positive_fields(
        tower_height_above_deck_m=tower_height_above_deck_m,
        main_span_m=main_span_m,
        stay_angle_deg=stay_angle_deg,
    )
    ratio = tower_height_above_deck_m / main_span_m
    if ratio > 0.15:
        state = "geometry_cable_stayed"
    elif ratio > 0.08:
        state = "geometry_extradosed"
    else:
        state = "geometry_girder_with_assist"
    return {
        "state": state,
        "height_span_ratio": round(ratio, 4),
        "stay_angle_deg": stay_angle_deg,
    }
