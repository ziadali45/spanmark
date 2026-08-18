"""Tests for wind farm access."""

from spanmark.wind_farm_access import blade_transport_check, nacelle_axle_loads


def test_blade_transport_check() -> None:
    result = blade_transport_check(
        blade_length_m=80.0,
        route_min_radius_m=70.0,
        bridge_clearance_m=5.5,
    )
    assert result["required_radius_m"] == 64.0
    assert result["state"] == "blade_transport_feasible"


def test_nacelle_axle_loads() -> None:
    result = nacelle_axle_loads(nacelle_weight_t=120.0, axle_lines=10)
    assert result["load_per_axle_t"] == 12.0
    assert result["state"] == "axle_loads_acceptable"
