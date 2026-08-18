"""Tests for temporary works."""

from spanmark.temporary_works import falsework_foundation, prop_layout


def test_prop_layout() -> None:
    result = prop_layout(total_load_kn=1000.0, prop_capacity_kn=100.0)
    assert result["factored_load_kn"] == 1500.0
    assert result["props_required"] == 16


def test_falsework_foundation() -> None:
    result = falsework_foundation(
        prop_load_kn=100.0,
        pad_area_m2=1.0,
        allowable_bearing_kpa=150.0,
    )
    assert result["bearing_pressure_kpa"] == 100.0
    assert result["state"] == "foundation_adequate"
