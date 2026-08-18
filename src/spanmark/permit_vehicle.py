"""Permit vehicles: abnormal loads crossing structures.

Abnormal indivisible loads cross under permit with
escorts, speed limits, and lane positioning.
Bending demand against rating states conditions.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def permit_crossing_conditions(
    *,
    vehicle_weight_t: float,
    rated_capacity_t: float,
    axles: int,
    span_m: float,
) -> dict[str, Any]:
    """Conditions for an abnormal load crossing.

    Utilisation against rating decides escort, speed,
    and whether the crossing happens alone at night
    or not at all.
    """
    require_positive_fields(
        vehicle_weight_t=vehicle_weight_t,
        rated_capacity_t=rated_capacity_t,
        span_m=span_m,
    )
    if axles < 2:
        raise ValidationError("permit vehicle needs at least two axles")
    utilisation = vehicle_weight_t / rated_capacity_t
    axle_load = vehicle_weight_t / axles
    if utilisation > 1.0:
        state = "crossing_refused_over_rating"
        conditions: list[str] = []
    elif utilisation > 0.85:
        state = "crossing_solo_night_escorted"
        conditions = ["solo_crossing", "escort", "speed_10kmh", "centre_lane"]
    elif utilisation > 0.7:
        state = "crossing_escorted"
        conditions = ["escort", "speed_25kmh"]
    else:
        state = "crossing_standard_permit"
        conditions = ["escort"]
    return {
        "state": state,
        "utilisation": round(utilisation, 4),
        "axle_load_t": round(axle_load, 4),
        "conditions": conditions,
    }


def dynamic_allowance(
    *,
    speed_kmh: float,
    deck_roughness: float,
    span_m: float,
) -> dict[str, Any]:
    """Dynamic amplification allowance by speed and roughness.

    Slow escorted crossings nearly eliminate impact;
    rough decks at speed amplify axle loads well
    beyond static weight.
    """
    require_positive_fields(span_m=span_m)
    if speed_kmh < 0.0 or not 0.0 <= deck_roughness <= 1.0:
        raise ValidationError("speed nonnegative, roughness in [0, 1]")
    allowance = 0.05 + 0.25 * deck_roughness * min(speed_kmh / 80.0, 1.0)
    if span_m > 60.0:
        allowance *= 0.7
    state = "dynamic_allowance_high_slow_down" if allowance > 0.25 else "dynamic_allowance_ordinary"
    return {
        "state": state,
        "dynamic_allowance_share": round(allowance, 4),
    }
