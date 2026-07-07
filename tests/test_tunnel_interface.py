"""Tests for tunnel interface."""

from spanmark.tunnel_interface import lighting_transition, ventilation_demand


def test_lighting_transition() -> None:
    result = lighting_transition(
        outside_luminance_cd_m2=5000.0,
        tunnel_length_m=1000.0,
        design_speed_kmh=80.0,
    )
    assert result["threshold_luminance_cd_m2"] == 500.0


def test_ventilation_demand() -> None:
    result = ventilation_demand(
        tunnel_length_m=1000.0,
        traffic_vehicles_per_hour=2000.0,
        cross_section_area_m2=60.0,
    )
    assert result["airflow_m3_per_second"] == 100.0
    assert result["state"] == "ventilation_plant_material"
