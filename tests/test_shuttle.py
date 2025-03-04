"""Single-lane shuttle working capacity screening."""

from __future__ import annotations

import pytest

from spanmark import shuttle
from spanmark.errors import ValidationError

_BASE = {
    "shuttle_length_m": 200.0,
    "speed_kmh": 36.0,
    "green_s": 40.0,
    "saturation_flow_veh_h": 1_800.0,
    "demand_veh_h": 400.0,
    "queue_storage_veh": 50.0,
    "vehicle_spacing_m": 6.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return shuttle.shuttle_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_clearance_and_cycle_capacity() -> None:
    assert shuttle.clearance_time_s(shuttle_length_m=200.0, speed_kmh=36.0) == 20.0
    capacity = shuttle.cycle_capacity_veh_h(
        green_s=40.0, cycle_s=120.0, saturation_flow_veh_h=1_800.0
    )
    assert capacity == 600.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["degree_of_saturation"] == 0.6667
    assert answer["queue_length_m"] == 80.0
    assert answer["state"] == "acceptable"
    assert _assess(demand_veh_h=700.0)["state"] == "demand_exceeds_capacity"
    assert _assess(queue_storage_veh=10.0)["state"] == "queue_storage_exceeded"
    assert _assess(demand_veh_h=560.0)["state"] == "saturation_high"


def test_shuttle_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(speed_kmh=0.0)


_CONVOY = {
    "shuttle_length_m": 800.0,
    "convoy_speed_kmh": 20.0,
    "vehicles_per_convoy": 25,
    "headway_s": 3.0,
    "cycle_s": 600.0,
    "demand_veh_h": 100.0,
    "escort_count": 1,
}


def _convoy(**overrides: float) -> dict[str, object]:
    return shuttle.convoy_assessment(**{**_CONVOY, **overrides})  # type: ignore[arg-type]


def test_convoy_states() -> None:
    answer = _convoy()
    assert answer["capacity_veh_h"] == 150.0
    assert answer["state"] == "acceptable"
    assert _convoy(escort_count=0)["state"] == "no_escort_vehicle"
    assert _convoy(vehicles_per_convoy=60)["state"] == "platoon_longer_than_shuttle"
    assert _convoy(demand_veh_h=200.0)["state"] == "demand_exceeds_capacity"
    assert _convoy(demand_veh_h=140.0)["state"] == "convoy_saturation_high"
    with pytest.raises(ValidationError):
        _convoy(vehicles_per_convoy=0)
