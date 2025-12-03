"""Pump station cycling and standby screening."""

from __future__ import annotations

import pytest

from spanmark import pump_station
from spanmark.errors import ValidationError

_BASE = {
    "wet_well_volume_m3": 30.0,
    "inflow_m3_s": 0.1,
    "pump_rate_m3_s": 0.3,
    "standby_rate_m3_s": 0.3,
    "design_inflow_m3_s": 0.25,
    "storage_minutes": 120.0,
    "outage_minutes": 60.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return pump_station.pump_station_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_cycle_time() -> None:
    cycle = pump_station.cycle_time_minutes(
        wet_well_volume_m3=30.0, inflow_m3_s=0.1, pump_rate_m3_s=0.3
    )
    assert cycle == 7.5


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["starts_per_hour"] == 8.0
    assert answer["state"] == "acceptable"
    assert _assess(pump_rate_m3_s=0.08)["state"] == "pump_cannot_draw_down"
    assert _assess(standby_rate_m3_s=0.2)["state"] == "standby_capacity_insufficient"
    assert _assess(storage_minutes=30.0)["state"] == "outage_storage_insufficient"
    assert _assess(wet_well_volume_m3=5.0)["state"] == "starts_per_hour_high"


def test_pump_station_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(storage_minutes=-1.0)


def test_pumping_energy_reasonable() -> None:
    result = pump_station.pumping_energy_cost(
        flow_m3_s=0.5,
        lift_head_m=10.0,
        condition="serviced",
        running_hours_per_year=1_000.0,
        tariff_cents_per_kwh=20,
        standby_test_hours_per_year=52.0,
    )
    assert result["efficiency_share"] == 0.72
    assert result["shaft_power_kw"] == 68.125
    assert result["annual_energy_kwh"] == 71_667.5
    assert result["state"] == "pumping_energy_reasonable"


def test_pumping_energy_worn_waste() -> None:
    result = pump_station.pumping_energy_cost(
        flow_m3_s=0.5,
        lift_head_m=10.0,
        condition="severely_worn",
        running_hours_per_year=1_000.0,
        tariff_cents_per_kwh=20,
        standby_test_hours_per_year=52.0,
    )
    assert result["waste_share_vs_new"] == 0.4615
    assert result["state"] == "pump_severely_worn_overhaul"
