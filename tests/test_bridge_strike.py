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


def test_strike_risk_bands() -> None:
    low = strike_risk(clearance_m=4.8, strikes_per_year=0.5, traffic_vehicles_per_day=5000.0)
    assert low["clearance_margin_m"] == -0.23
    assert low["state"] == "low_clearance_signing_review"
    tight = strike_risk(clearance_m=5.2, strikes_per_year=0.0, traffic_vehicles_per_day=5000.0)
    assert tight["clearance_margin_m"] == 0.17
    assert tight["state"] == "clearance_tight_monitor"
    adequate = strike_risk(clearance_m=5.8, strikes_per_year=0.0, traffic_vehicles_per_day=5000.0)
    assert adequate["clearance_margin_m"] == 0.77
    assert adequate["strikes_per_million_vehicles"] == 0.0
    assert adequate["state"] == "clearance_adequate"


def test_protection_beam_load_bands() -> None:
    severe = protection_beam_load(vehicle_mass_t=10.0, speed_kmh=36.0)
    assert severe["state"] == "beam_load_severe"
    high = protection_beam_load(vehicle_mass_t=10.0, speed_kmh=36.0, beam_deflection_m=0.4)
    assert high["mean_beam_force_kn"] == 1250.0
    assert high["state"] == "beam_load_high"
    ordinary = protection_beam_load(vehicle_mass_t=2.0, speed_kmh=36.0, beam_deflection_m=0.4)
    assert ordinary["impact_energy_kj"] == 100.0
    assert ordinary["mean_beam_force_kn"] == 250.0
    assert ordinary["state"] == "beam_load_ordinary"
