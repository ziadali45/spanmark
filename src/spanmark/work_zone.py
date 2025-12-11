"""Work zone traffic control on the bridge.

Lane closures on a bridge have no escape shoulder, so
taper length, buffer space, and advance warning decide
whether drivers merge calmly or brake into the queue.
Screening taper length against speed, buffer against
stopping distance, and sign spacing names a layout that
protects the crew without creating the crash upstream.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    kmh_to_m_s,
    lookup_named_row,
    require_finite_range,
    require_positive,
    state_result,
)

# Advance warning signs closer than this at highway speed
# arrive faster than drivers can read and react.
SIGN_SPACING_MIN_M = 150.0


def taper_length_m(*, speed_kmh: float, lane_width_m: float) -> float:
    """Merging taper length for the approach speed.

    The taper gives drivers distance to perceive the
    closure and change lanes; length grows with speed
    and the width of lane being surrendered.
    """
    speed = require_positive(speed_kmh, "speed_kmh", max_value=200.0)
    width = require_positive(lane_width_m, "lane_width_m", max_value=10.0)
    return round(speed * speed * width / 155.0, 4)


def stopping_distance_m(*, speed_kmh: float, reaction_s: float, deceleration_m_s2: float) -> float:
    """Distance to stop from approach speed.

    Buffer space exists for the driver who does not merge:
    it must hold a full stop before the work area, not
    merely look empty on the drawing.
    """
    speed = require_positive(speed_kmh, "speed_kmh", max_value=200.0)
    reaction = require_positive(reaction_s, "reaction_s", max_value=10.0)
    deceleration = require_positive(deceleration_m_s2, "deceleration_m_s2", max_value=10.0)
    velocity = kmh_to_m_s(speed)
    return round(velocity * reaction + velocity * velocity / (2.0 * deceleration), 4)


def work_zone_assessment(
    *,
    speed_kmh: float,
    lane_width_m: float,
    taper_provided_m: float,
    buffer_provided_m: float,
    reaction_s: float,
    deceleration_m_s2: float,
    sign_spacing_m: float,
    queue_length_m: float,
    advance_warning_m: float,
) -> dict[str, Any]:
    """Screen taper, buffer, signs, and queue warning."""
    taper_provided = require_positive(taper_provided_m, "taper_provided_m", max_value=2_000.0)
    buffer = require_positive(buffer_provided_m, "buffer_provided_m", max_value=2_000.0)
    spacing = require_positive(sign_spacing_m, "sign_spacing_m", max_value=2_000.0)
    queue = require_finite_range(queue_length_m, "queue_length_m", 0.0, 20_000.0)
    warning = require_positive(advance_warning_m, "advance_warning_m", max_value=20_000.0)
    taper = taper_length_m(speed_kmh=speed_kmh, lane_width_m=lane_width_m)
    stopping = stopping_distance_m(
        speed_kmh=speed_kmh, reaction_s=reaction_s, deceleration_m_s2=deceleration_m_s2
    )
    state = first_failure_state(
        (taper_provided < taper, "taper_too_short"),
        (buffer < stopping, "buffer_insufficient"),
        (queue > warning, "queue_beyond_warning"),
        (spacing < SIGN_SPACING_MIN_M, "signs_too_close"),
    )
    return state_result(
        state,
        taper_length_m=taper,
        stopping_distance_m=stopping,
    )


# Capacity share remaining by closure type, and the
# delay multiplier queued drivers feel beyond the simple
# capacity arithmetic once stop-start waves form.
CLOSURE_CAPACITY = (
    ("shoulder_only", 0.9, 1.1),
    ("one_lane_of_two", 0.45, 1.6),
    ("one_lane_of_three", 0.65, 1.3),
    ("contraflow", 0.55, 1.4),
    ("full_closure_detour", 0.0, 2.5),
)


def closure_delay_estimate(
    *,
    closure_type: str,
    traffic_vehicles_per_hour: float,
    road_capacity_vehicles_per_hour: float,
    closure_hours: float,
    value_of_time_cents_per_vehicle_hour: int,
    detour_extra_km: float,
) -> dict[str, Any]:
    """Delay cost of a lane closure against its capacity.

    Demand over remaining capacity queues; the queue
    grows for every hour the closure lasts and discharges
    after it lifts. Vehicle-hours of delay at the stated
    value of time, plus detour distance where the road
    closes outright, price the closure honestly against
    night working and accelerated methods.
    """
    demand = require_positive(
        traffic_vehicles_per_hour, "traffic_vehicles_per_hour", max_value=1_000_000.0
    )
    capacity = require_positive(
        road_capacity_vehicles_per_hour, "road_capacity_vehicles_per_hour", max_value=1_000_000.0
    )
    hours = require_positive(closure_hours, "closure_hours", max_value=1_000.0)
    value = require_positive(
        float(value_of_time_cents_per_vehicle_hour),
        "value_of_time_cents_per_vehicle_hour",
        max_value=1_000_000.0,
    )
    detour = require_finite_range(detour_extra_km, "detour_extra_km", 0.0, 1_000.0)
    (_closure_name, capacity_share, delay_multiplier), closure_known = lookup_named_row(
        CLOSURE_CAPACITY, closure_type, 1
    )
    remaining_capacity = capacity * capacity_share
    queue_growth_per_hour = max(demand - remaining_capacity, 0.0)
    peak_queue_vehicles = queue_growth_per_hour * hours
    vehicle_hours_delay = 0.5 * peak_queue_vehicles * hours * delay_multiplier
    detour_vehicle_km = demand * hours * detour if capacity_share == 0.0 else 0.0
    delay_cost_cents = vehicle_hours_delay * value
    delay_verdict = first_failure_state(
        (not closure_known, "closure_type_unknown_one_lane_assumed"),
        (capacity_share == 0.0 and detour <= 0.0, "full_closure_without_detour"),
        (peak_queue_vehicles > 5_000.0, "queue_spills_beyond_network"),
        (queue_growth_per_hour > 0.0 and hours >= 8.0, "all_day_queue_growth"),
        ok_state="closure_delay_manageable",
    )
    delay_result = state_result(
        delay_verdict,
        closure_type=closure_type,
        remaining_capacity_vehicles_per_hour=round(remaining_capacity, 2),
        peak_queue_vehicles=round(peak_queue_vehicles, 2),
        vehicle_hours_delay=round(vehicle_hours_delay, 2),
        detour_vehicle_km=round(detour_vehicle_km, 2),
        delay_cost_cents=round(delay_cost_cents, 2),
    )
    return delay_result
