"""Wind loading: pressure, drag, and deck stability.

Wind pushes decks sideways, lifts them, and twists
them. Static pressure sizes bearings and towers;
dynamic response decides whether traffic closes and
whether the deck itself stays calm.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError


def wind_pressure(
    *,
    wind_speed_ms: float,
    deck_depth_m: float,
    span_m: float,
    drag_coefficient: float = 1.3,
    air_density_kg_m3: float = 1.225,
) -> dict[str, Any]:
    """Static wind force on the deck elevation.

    Pressure grows with speed squared; force is
    pressure times exposed area times drag shape.
    Bearings and towers must carry it sideways
    without the deck walking off its supports.
    """
    for name, value in (
        ("wind_speed_ms", wind_speed_ms),
        ("deck_depth_m", deck_depth_m),
        ("span_m", span_m),
        ("drag_coefficient", drag_coefficient),
        ("air_density_kg_m3", air_density_kg_m3),
    ):
        if value <= 0.0:
            raise ValidationError(f"{name} must be positive")
    pressure_pa = 0.5 * air_density_kg_m3 * wind_speed_ms**2
    force_kn = pressure_pa * drag_coefficient * deck_depth_m * span_m / 1000.0
    if wind_speed_ms >= 35.0:
        state = "wind_extreme_traffic_closure_likely"
    elif wind_speed_ms >= 25.0:
        state = "wind_high_sided_vehicles_at_risk"
    else:
        state = "wind_ordinary"
    return {
        "state": state,
        "pressure_pa": round(pressure_pa, 4),
        "force_kn": round(force_kn, 4),
        "force_per_metre_kn": round(force_kn / span_m, 4),
    }


def flutter_screening(
    *,
    deck_width_m: float,
    torsional_frequency_hz: float,
    vertical_frequency_hz: float,
    design_wind_speed_ms: float,
) -> dict[str, Any]:
    """Flutter screening from frequency ratio and deck width.

    Flutter couples vertical and torsional motion;
    critical speed rises with deck width and torsional
    frequency. Screening states whether wind tunnel
    testing is unavoidable or the section is calm by
    proportion.
    """
    for name, value in (
        ("deck_width_m", deck_width_m),
        ("torsional_frequency_hz", torsional_frequency_hz),
        ("vertical_frequency_hz", vertical_frequency_hz),
        ("design_wind_speed_ms", design_wind_speed_ms),
    ):
        if value <= 0.0:
            raise ValidationError(f"{name} must be positive")
    frequency_ratio = torsional_frequency_hz / vertical_frequency_hz
    critical_speed = 2.5 * deck_width_m * torsional_frequency_hz * frequency_ratio
    margin = critical_speed / design_wind_speed_ms
    if margin < 1.2:
        state = "flutter_margin_inadequate_wind_tunnel_required"
    elif margin < 1.5:
        state = "flutter_margin_thin"
    else:
        state = "flutter_screening_passed"
    return {
        "state": state,
        "frequency_ratio": round(frequency_ratio, 4),
        "critical_flutter_speed_ms": round(critical_speed, 4),
        "margin_ratio": round(margin, 4),
    }
