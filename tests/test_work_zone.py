"""Work zone taper and buffer screening."""

from __future__ import annotations

import pytest

from spanmark import work_zone
from spanmark.errors import ValidationError

_BASE = {
    "speed_kmh": 80.0,
    "lane_width_m": 3.6,
    "taper_provided_m": 160.0,
    "buffer_provided_m": 150.0,
    "reaction_s": 2.5,
    "deceleration_m_s2": 3.4,
    "sign_spacing_m": 200.0,
    "queue_length_m": 300.0,
    "advance_warning_m": 800.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return work_zone.work_zone_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_taper_and_stopping_distance() -> None:
    assert work_zone.taper_length_m(speed_kmh=80.0, lane_width_m=3.6) == 148.6452
    stopping = work_zone.stopping_distance_m(speed_kmh=80.0, reaction_s=2.5, deceleration_m_s2=3.4)
    assert stopping == 128.1772


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["taper_length_m"] == 148.6452
    assert answer["state"] == "acceptable"
    assert _assess(taper_provided_m=100.0)["state"] == "taper_too_short"
    assert _assess(buffer_provided_m=80.0)["state"] == "buffer_insufficient"
    assert _assess(queue_length_m=1_000.0)["state"] == "queue_beyond_warning"
    assert _assess(sign_spacing_m=100.0)["state"] == "signs_too_close"


def test_work_zone_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(queue_length_m=-1.0)


def test_closure_delay_manageable() -> None:
    result = work_zone.closure_delay_estimate(
        closure_type="one_lane_of_three",
        traffic_vehicles_per_hour=2_000.0,
        road_capacity_vehicles_per_hour=4_000.0,
        closure_hours=6.0,
        value_of_time_cents_per_vehicle_hour=1_500,
        detour_extra_km=0.0,
    )
    assert result["remaining_capacity_vehicles_per_hour"] == 2_600.0
    assert result["peak_queue_vehicles"] == 0.0
    assert result["state"] == "closure_delay_manageable"


def test_closure_delay_queue() -> None:
    result = work_zone.closure_delay_estimate(
        closure_type="one_lane_of_two",
        traffic_vehicles_per_hour=2_000.0,
        road_capacity_vehicles_per_hour=2_400.0,
        closure_hours=6.0,
        value_of_time_cents_per_vehicle_hour=1_500,
        detour_extra_km=0.0,
    )
    assert result["peak_queue_vehicles"] == 5_520.0
    assert result["state"] == "queue_spills_beyond_network"
