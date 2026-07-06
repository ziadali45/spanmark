"""Tests for cofferdam design."""

from spanmark.cofferdam_design import hydrostatic_load, seepage_pumping


def test_hydrostatic_load() -> None:
    result = hydrostatic_load(water_depth_m=6.0, wall_length_m=20.0)
    assert result["net_thrust_kn_per_metre"] == 176.58
    assert result["state"] == "cofferdam_substantial"


def test_seepage_pumping() -> None:
    result = seepage_pumping(
        permeability_m_per_second=1e-4,
        head_difference_m=5.0,
        flow_path_m=10.0,
        base_area_m2=200.0,
    )
    assert result["hydraulic_gradient"] == 0.5
    assert result["seepage_litres_per_second"] == 10.0
