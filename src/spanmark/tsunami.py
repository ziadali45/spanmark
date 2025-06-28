"""Tsunami inundation at coastal crossings.

A tsunami arrives as a fast-rising flood with debris in
it, not as a breaking wave: water depth at the deck,
current speed through the spans, and drawdown that
strands vessels against piers decide the damage.
Screening states inundation depth over the approach,
hydrodynamic load on the superstructure, and whether
the deck itself is overtopped.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    dynamic_pressure_kpa,
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Seawater density for hydrodynamic load, kilograms per
# cubic metre, with debris bulking left to the drag term.
SEAWATER_DENSITY_KG_M3 = 1025.0
# Drag coefficient of a girder deck broadside to flow,
# debris mat against the parapet included.
DECK_DRAG_COEFFICIENT = 2.0


def bore_speed_m_s(*, water_depth_m: float) -> float:
    """Speed of the inundation front in stated depth.

    Shallow-water celerity: the front travels at the
    square root of gravity times depth, which is why
    evacuation time shrinks so fast near the shore.
    """
    depth = require_positive(water_depth_m, "water_depth_m", max_value=100.0)
    return round(math.sqrt(GRAVITY_M_S2 * depth), 3)


def deck_load_kn_per_m(*, flow_depth_m: float, flow_speed_m_s: float) -> float:
    """Hydrodynamic load on a submerged deck edge, per metre.

    Drag on the girder depth the water actually reaches;
    a deck overtopped by a metre carries the load of a
    wall, not of a bridge.
    """
    depth = require_finite_range(flow_depth_m, "flow_depth_m", 0.0, 50.0)
    speed = require_finite_range(flow_speed_m_s, "flow_speed_m_s", 0.0, 30.0)
    pressure = dynamic_pressure_kpa(
        density_kg_m3=SEAWATER_DENSITY_KG_M3,
        speed_m_s=speed,
        coefficient=DECK_DRAG_COEFFICIENT,
    )
    return round(pressure * depth, 2)


def tsunami_assessment(
    *,
    wave_height_m: float,
    deck_elevation_m: float,
    approach_elevation_m: float,
    girder_depth_m: float,
    lateral_capacity_kn_per_m: float,
) -> dict[str, Any]:
    """Screen one tsunami height against the crossing.

    Approach inundation closes the road long before the
    deck is touched; deck overtopping and lateral load
    against capacity decide whether it reopens at all.
    """
    wave = require_positive(wave_height_m, "wave_height_m", max_value=50.0)
    deck = require_finite_range(deck_elevation_m, "deck_elevation_m", 0.0, 200.0)
    approach = require_finite_range(approach_elevation_m, "approach_elevation_m", 0.0, 200.0)
    girder = require_positive(girder_depth_m, "girder_depth_m", max_value=20.0)
    capacity = require_positive(
        lateral_capacity_kn_per_m, "lateral_capacity_kn_per_m", max_value=100_000.0
    )
    approach_depth = max(wave - approach, 0.0)
    deck_submergence = max(wave - (deck - girder), 0.0)
    speed = bore_speed_m_s(water_depth_m=max(wave, 0.01))
    load = deck_load_kn_per_m(flow_depth_m=min(deck_submergence, girder), flow_speed_m_s=speed)
    state = first_failure_state(
        (load > capacity, "deck_swept"),
        (wave > deck, "deck_overtopped"),
        (deck_submergence > 0.0, "girders_submerged"),
        (approach_depth > 0.5, "approach_inundated"),
        ok_state="crossing_dry",
    )
    return state_result(
        state,
        bore_speed_m_s=speed,
        approach_depth_m=round(approach_depth, 2),
        deck_load_kn_per_m=load,
        load_margin_kn_per_m=round(capacity - load, 2),
    )
