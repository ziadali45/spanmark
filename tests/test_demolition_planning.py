"""Tests for demolition planning."""

from spanmark.demolition_planning import debris_quantities, drop_zone_radius


def test_debris_quantities() -> None:
    result = debris_quantities(
        concrete_volume_m3=100.0,
        steel_mass_t=50.0,
        asphalt_volume_m3=10.0,
    )
    assert result["total_debris_t"] == 313.0
    assert result["truck_loads"] == 16


def test_drop_zone_radius() -> None:
    result = drop_zone_radius(structure_height_m=20.0)
    assert result["exclusion_radius_m"] == 30.0
    assert result["state"] == "drop_zone_substantial"
