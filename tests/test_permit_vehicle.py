"""Tests for permit vehicle crossings."""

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
