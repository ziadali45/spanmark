"""Tests for permit vehicle crossings."""

import pytest

from spanmark.errors import ValidationError
from spanmark.permit_vehicle import dynamic_allowance, permit_crossing_conditions


def test_permit_crossing_conditions() -> None:
    result = permit_crossing_conditions(
        vehicle_weight_t=90.0,
        rated_capacity_t=100.0,
        axles=9,
        span_m=30.0,
    )
    assert result["utilisation"] == 0.9
    assert result["state"] == "crossing_solo_night_escorted"
    assert "solo_crossing" in result["conditions"]


def test_dynamic_allowance() -> None:
    result = dynamic_allowance(speed_kmh=10.0, deck_roughness=0.2, span_m=30.0)
    assert result["dynamic_allowance_share"] < 0.1


def test_permit_crossing_bands() -> None:
    refused = permit_crossing_conditions(
        vehicle_weight_t=120.0, rated_capacity_t=100.0, axles=10, span_m=30.0
    )
    assert refused["state"] == "crossing_refused_over_rating"
    assert refused["conditions"] == []
    assert refused["axle_load_t"] == 12.0
    escorted = permit_crossing_conditions(
        vehicle_weight_t=80.0, rated_capacity_t=100.0, axles=8, span_m=30.0
    )
    assert escorted["state"] == "crossing_escorted"
    assert escorted["conditions"] == ["escort", "speed_25kmh"]
    standard = permit_crossing_conditions(
        vehicle_weight_t=60.0, rated_capacity_t=100.0, axles=6, span_m=30.0
    )
    assert standard["state"] == "crossing_standard_permit"
    assert standard["conditions"] == ["escort"]
    with pytest.raises(ValidationError, match="at least two axles"):
        permit_crossing_conditions(
            vehicle_weight_t=60.0, rated_capacity_t=100.0, axles=1, span_m=30.0
        )


def test_dynamic_allowance_branches() -> None:
    rough_fast = dynamic_allowance(speed_kmh=80.0, deck_roughness=1.0, span_m=30.0)
    assert rough_fast["dynamic_allowance_share"] == 0.3
    assert rough_fast["state"] == "dynamic_allowance_high_slow_down"
    long_span = dynamic_allowance(speed_kmh=80.0, deck_roughness=1.0, span_m=90.0)
    assert long_span["dynamic_allowance_share"] == 0.21
    assert long_span["state"] == "dynamic_allowance_ordinary"
    with pytest.raises(ValidationError, match="roughness"):
        dynamic_allowance(speed_kmh=10.0, deck_roughness=1.5, span_m=30.0)
