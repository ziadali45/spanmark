"""Tests for movement joint sizing."""

from spanmark.movement_joint import movement_range


def test_movement_range() -> None:
    result = movement_range(deck_length_m=100.0, temperature_range_c=50.0)
    assert result["thermal_movement_mm"] == 60.0
    assert result["required_capacity_mm"] == 75.0
    assert result["state"] == "strip_seal_suitable"


def test_movement_range_long_deck() -> None:
    result = movement_range(
        deck_length_m=400.0,
        temperature_range_c=60.0,
        creep_shrinkage_mm=40.0,
    )
    assert result["total_movement_mm"] == 328.0
    assert result["state"] == "modular_joint_required"
