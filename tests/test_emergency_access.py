"""Tests for emergency access."""

from spanmark.emergency_access import appliance_access, response_time_impact


def test_appliance_access() -> None:
    result = appliance_access(clear_width_m=3.0, headroom_m=4.5, axle_capacity_t=15.0)
    assert result["state"] == "emergency_access_blocked"
    assert result["issues"] == ["width_below_appliance_minimum"]


def test_response_time_impact() -> None:
    result = response_time_impact(normal_route_km=5.0, detour_route_km=15.0)
    assert result["extra_minutes_per_call"] == 12.0
    assert result["state"] == "response_delay_critical_temporary_crossing"


def test_appliance_access_bands() -> None:
    adequate = appliance_access(clear_width_m=4.0, headroom_m=4.5, axle_capacity_t=15.0)
    assert adequate["issues"] == []
    assert adequate["state"] == "emergency_access_adequate"
    low = appliance_access(clear_width_m=4.0, headroom_m=3.5, axle_capacity_t=15.0)
    assert low["issues"] == ["headroom_below_appliance_minimum"]
    weak = appliance_access(clear_width_m=4.0, headroom_m=4.5, axle_capacity_t=10.0)
    assert weak["issues"] == ["axle_capacity_below_appliance"]
    assert weak["state"] == "emergency_access_blocked"


def test_response_time_bands() -> None:
    material = response_time_impact(normal_route_km=5.0, detour_route_km=10.0)
    assert material["extra_minutes_per_call"] == 6.0
    assert material["annual_delay_hours"] == 10.0
    assert material["state"] == "response_delay_material"
    minor = response_time_impact(normal_route_km=5.0, detour_route_km=7.0)
    assert minor["extra_minutes_per_call"] == 2.4
    assert minor["state"] == "response_delay_minor"
