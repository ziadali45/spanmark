"""Suspension erection: cable spinning and deck lifting.

Main cables are spun wire by wire or placed as
prefabricated strands. Spinning rate and lifting
units state programme.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def cable_spinning_time(
    *,
    total_wires: int,
    wires_per_trip: int,
    trip_hours: float,
    spinning_wheels: int = 2,
) -> dict[str, Any]:
    """Time to spin main cable wires.

    Trips per wheel state spinning duration before
    compaction and wrapping.
    """
    require_positive_fields(
        total_wires=float(total_wires),
        wires_per_trip=float(wires_per_trip),
        trip_hours=trip_hours,
        spinning_wheels=float(spinning_wheels),
    )
    trips = total_wires / wires_per_trip
    hours = trips * trip_hours / spinning_wheels
    days = hours / 20.0
    if days > 180.0:
        state = "spinning_long_programme_critical"
    elif days > 90.0:
        state = "spinning_material_duration"
    else:
        state = "spinning_compact"
    return {
        "state": state,
        "spinning_trips": round(trips, 4),
        "spinning_days": round(days, 4),
    }


def deck_lifting_units(
    *,
    deck_length_m: float,
    unit_length_m: float,
    unit_weight_t: float,
    lifting_capacity_t: float,
) -> dict[str, Any]:
    """Deck lifting unit count and capacity check.

    Unit weight against strand jack capacity states
    lifting feasibility from barges below.
    """
    require_positive_fields(
        deck_length_m=deck_length_m,
        unit_length_m=unit_length_m,
        unit_weight_t=unit_weight_t,
        lifting_capacity_t=lifting_capacity_t,
    )
    units = int(deck_length_m / unit_length_m) + 1
    utilisation = unit_weight_t / lifting_capacity_t
    if utilisation > 1.0:
        state = "unit_too_heavy_for_jacks"
    elif utilisation > 0.85:
        state = "lifting_margin_thin"
    else:
        state = "lifting_feasible"
    return {
        "state": state,
        "lifting_units": units,
        "capacity_utilisation": round(utilisation, 4),
    }
