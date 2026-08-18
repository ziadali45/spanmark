"""Bus priority: lanes and signal priority on bridges.

Buses carry more people per metre than cars.
Lane allocation and journey time savings state
priority case.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def person_throughput(
    *,
    bus_flow_per_hour: float,
    bus_occupancy: float,
    car_flow_per_hour: float,
    car_occupancy: float = 1.3,
) -> dict[str, Any]:
    """Person throughput by mode across a bridge lane.

    People per hour, not vehicles, states whether
    a bus lane earns its road space.
    """
    require_nonnegative_fields(
        bus_flow_per_hour=bus_flow_per_hour,
        car_flow_per_hour=car_flow_per_hour,
    )
    require_positive_fields(bus_occupancy=bus_occupancy, car_occupancy=car_occupancy)
    bus_people = bus_flow_per_hour * bus_occupancy
    car_people = car_flow_per_hour * car_occupancy
    total_people = bus_people + car_people
    bus_share = bus_people / total_people if total_people else 0.0
    if bus_share > 0.5:
        state = "bus_lane_justified_by_throughput"
    elif bus_share > 0.3:
        state = "bus_priority_marginal"
    else:
        state = "general_traffic_lane_retained"
    return {
        "state": state,
        "bus_people_per_hour": round(bus_people, 4),
        "car_people_per_hour": round(car_people, 4),
        "bus_person_share": round(bus_share, 4),
    }


def journey_time_saving(
    *,
    route_length_km: float,
    congested_speed_kmh: float,
    bus_lane_speed_kmh: float,
    passengers_per_day: float,
) -> dict[str, Any]:
    """Passenger time saved by bus priority lane.

    Speed gain over route length times passengers
    states daily benefit.
    """
    require_positive_fields(
        route_length_km=route_length_km,
        congested_speed_kmh=congested_speed_kmh,
        bus_lane_speed_kmh=bus_lane_speed_kmh,
        passengers_per_day=passengers_per_day,
    )
    congested_minutes = route_length_km / congested_speed_kmh * 60.0
    priority_minutes = route_length_km / bus_lane_speed_kmh * 60.0
    saving_minutes = congested_minutes - priority_minutes
    daily_hours_saved = saving_minutes * passengers_per_day / 60.0
    return {
        "state": "saving_quantified",
        "saving_minutes_per_trip": round(saving_minutes, 4),
        "passenger_hours_saved_daily": round(daily_hours_saved, 4),
    }
