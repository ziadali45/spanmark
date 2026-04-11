"""Tests for pile foundation capacity."""

from spanmark.pile_foundation import pile_capacity


def test_pile_capacity() -> None:
    result = pile_capacity(
        pile_diameter_m=1.0,
        pile_length_m=20.0,
        shaft_friction_kpa=50.0,
        end_bearing_kpa=2000.0,
    )
    assert result["shaft_capacity_kn"] == 3141.5927
    assert result["toe_capacity_kn"] == 1570.7963
    assert result["friction_share"] == 0.6667
    assert result["state"] == "combined_resistance_pile"
