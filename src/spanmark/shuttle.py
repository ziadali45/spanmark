"""Single-lane shuttle working through bridge repairs.

Closing one lane halves the road but worse than halves
capacity: each direction waits for the shuttle section to
clear, and queues that cannot discharge in one green grow
without bound. Screening cycle capacity, queue storage,
and delay names whether signals suffice or the closure
needs a detour and a braver conversation.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    kmh_to_m_s,
    require_count,
    require_positive,
    state_result,
)

# Degree of saturation beyond this, queues stop clearing
# between cycles and delay stops being predictable.
SATURATION_LIMIT = 0.9


def clearance_time_s(*, shuttle_length_m: float, speed_kmh: float) -> float:
    """Time for the last vehicle to clear the single lane.

    All-red time is not inefficiency; it is the physical
    fact that opposing traffic cannot enter until the
    section empties, however impatient the queue.
    """
    length = require_positive(shuttle_length_m, "shuttle_length_m", max_value=10_000.0)
    speed = require_positive(speed_kmh, "speed_kmh", max_value=120.0)
    return round(length / kmh_to_m_s(speed), 3)


def cycle_capacity_veh_h(*, green_s: float, cycle_s: float, saturation_flow_veh_h: float) -> float:
    """Vehicles one direction discharges per hour of cycles."""
    green = require_positive(green_s, "green_s", max_value=600.0)
    cycle = require_positive(cycle_s, "cycle_s", max_value=1_200.0)
    flow = require_positive(saturation_flow_veh_h, "saturation_flow_veh_h", max_value=5_000.0)
    return round(flow * green / cycle, 3)


def shuttle_assessment(
    *,
    shuttle_length_m: float,
    speed_kmh: float,
    green_s: float,
    saturation_flow_veh_h: float,
    demand_veh_h: float,
    queue_storage_veh: float,
    vehicle_spacing_m: float,
) -> dict[str, Any]:
    """Screen one shuttle direction against demand and storage.

    Cycle time is two greens plus two clearances; demand
    above cycle capacity queues back through junctions the
    traffic management plan never drew.
    """
    demand = require_positive(demand_veh_h, "demand_veh_h", max_value=5_000.0)
    storage = require_positive(queue_storage_veh, "queue_storage_veh", max_value=10_000.0)
    spacing = require_positive(vehicle_spacing_m, "vehicle_spacing_m", max_value=30.0)
    clearance = clearance_time_s(shuttle_length_m=shuttle_length_m, speed_kmh=speed_kmh)
    cycle = 2.0 * green_s + 2.0 * clearance
    capacity = cycle_capacity_veh_h(
        green_s=green_s, cycle_s=cycle, saturation_flow_veh_h=saturation_flow_veh_h
    )
    saturation = demand / capacity
    queue_veh = demand * cycle / 3_600.0
    state = first_failure_state(
        (saturation > 1.0, "demand_exceeds_capacity"),
        (queue_veh > storage, "queue_storage_exceeded"),
        (saturation > SATURATION_LIMIT, "saturation_high"),
        ok_state="acceptable",
    )
    return state_result(
        state,
        clearance_time_s=clearance,
        cycle_time_s=round(cycle, 3),
        capacity_veh_h=capacity,
        degree_of_saturation=round(saturation, 4),
        queue_length_m=round(queue_veh * spacing, 3),
    )


def convoy_assessment(
    *,
    shuttle_length_m: float,
    convoy_speed_kmh: float,
    vehicles_per_convoy: int,
    headway_s: float,
    cycle_s: float,
    demand_veh_h: float,
    escort_count: int,
) -> dict[str, Any]:
    """Screen convoy working through single-lane sections.

    A pilot vehicle meters platoons past the works;
    capacity is platoon size over cycle time, and a
    convoy longer than the shuttle strands its tail in
    the opposing flow.
    """
    length = require_positive(shuttle_length_m, "shuttle_length_m", max_value=10_000.0)
    speed = require_positive(convoy_speed_kmh, "convoy_speed_kmh", max_value=100.0)
    vehicles = require_count(vehicles_per_convoy, "vehicles_per_convoy", max_count=1_000)
    headway = require_positive(headway_s, "headway_s", max_value=60.0)
    cycle = require_positive(cycle_s, "cycle_s", max_value=3_600.0)
    demand = require_positive(demand_veh_h, "demand_veh_h", max_value=5_000.0)
    escorts = require_count(escort_count, "escort_count", max_count=100, min_count=0)
    platoon_m = vehicles * headway * speed / 3.6
    capacity = vehicles * 3_600.0 / cycle
    state = first_failure_state(
        (escorts < 1, "no_escort_vehicle"),
        (platoon_m > length, "platoon_longer_than_shuttle"),
        (demand > capacity, "demand_exceeds_capacity"),
        (demand / capacity > 0.85, "convoy_saturation_high"),
        ok_state="acceptable",
    )
    return state_result(
        state,
        platoon_length_m=round(platoon_m, 4),
        capacity_veh_h=round(capacity, 4),
    )
