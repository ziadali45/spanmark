"""Tests for pile foundation capacity."""

from spanmark.pile_foundation import pile_capacity, pile_group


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


def test_pile_group() -> None:
    result = pile_group(
        pier_load_kn=20_000.0,
        single_pile_allowable_kn=1500.0,
        pile_spacing_m=3.0,
        pile_diameter_m=1.0,
    )
    assert result["group_efficiency"] == 0.85
    assert result["piles_needed"] == 16
    assert result["state"] == "pile_group_sized"


def test_pile_capacity_bands() -> None:
    friction = pile_capacity(
        pile_diameter_m=1.0, pile_length_m=30.0, shaft_friction_kpa=100.0, end_bearing_kpa=2000.0
    )
    assert friction["friction_share"] == 0.8571
    assert friction["state"] == "friction_pile_dominant"
    end_bearing = pile_capacity(
        pile_diameter_m=1.0, pile_length_m=5.0, shaft_friction_kpa=25.0, end_bearing_kpa=2000.0
    )
    assert end_bearing["friction_share"] == 0.2
    assert end_bearing["state"] == "end_bearing_pile_dominant"


def _group(load: float, spacing: float) -> dict:
    return pile_group(
        pier_load_kn=load,
        single_pile_allowable_kn=1500.0,
        pile_spacing_m=spacing,
        pile_diameter_m=1.0,
    )


def test_pile_group_bands() -> None:
    wide = _group(20_000.0, 6.0)
    assert wide["group_efficiency"] == 1.0
    assert wide["piles_needed"] == 14
    close = _group(20_000.0, 2.0)
    assert close["group_efficiency"] == 0.7
    assert close["piles_needed"] == 20
    assert close["state"] == "piles_too_close_group_penalty_high"
    large = _group(100_000.0, 3.0)
    assert large["piles_needed"] == 79
    assert large["state"] == "pile_group_very_large"
