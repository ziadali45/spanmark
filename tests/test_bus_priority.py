"""Tests for bus priority."""

from spanmark.bus_priority import journey_time_saving, person_throughput


def test_person_throughput() -> None:
    result = person_throughput(
        bus_flow_per_hour=60.0,
        bus_occupancy=40.0,
        car_flow_per_hour=1000.0,
    )
    assert result["bus_people_per_hour"] == 2400.0
    assert result["state"] == "bus_lane_justified_by_throughput"


def test_journey_time_saving() -> None:
    result = journey_time_saving(
        route_length_km=5.0,
        congested_speed_kmh=15.0,
        bus_lane_speed_kmh=30.0,
        passengers_per_day=10_000.0,
    )
    assert result["saving_minutes_per_trip"] == 10.0
