"""Tests for bridge strike risk."""

from spanmark.bridge_strike import protection_beam_load, strike_risk


def test_strike_risk() -> None:
    result = strike_risk(
        clearance_m=4.5,
        strikes_per_year=3.0,
        traffic_vehicles_per_day=5000.0,
    )
    assert result["state"] == "strike_hotspot_protection_beam"
    assert result["clearance_margin_m"] == -0.53


def test_protection_beam_load() -> None:
    result = protection_beam_load(vehicle_mass_t=10.0, speed_kmh=36.0)
    assert result["impact_energy_kj"] == 500.0
    assert result["mean_beam_force_kn"] == 2500.0
