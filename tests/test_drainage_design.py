"""Tests for drainage design."""

from spanmark.drainage_design import attenuation_volume, pipe_capacity


def test_attenuation_volume() -> None:
    result = attenuation_volume(
        impermeable_area_m2=10_000.0,
        design_rainfall_mm=50.0,
        allowable_discharge_litres_per_second=10.0,
    )
    assert result["inflow_volume_m3"] == 500.0
    assert result["storage_required_m3"] == 464.0


def test_pipe_capacity() -> None:
    result = pipe_capacity(diameter_mm=300.0, gradient_share=0.01)
    assert result["flow_litres_per_second"] > 50.0
