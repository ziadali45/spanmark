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
