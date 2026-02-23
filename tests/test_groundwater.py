"""Groundwater screening tests."""

from __future__ import annotations

from spanmark import groundwater


def test_uplift_and_flotation() -> None:
    assert groundwater.uplift_pressure_kpa(water_head_m=3.0) == 29.43
    result = groundwater.buoyancy_assessment(
        structure_weight_kn=50_000.0,
        displaced_volume_m3=2_000.0,
        water_head_m=3.0,
        plan_area_m2=500.0,
    )
    assert result["state"] == "acceptable"
    assert result["factor_against_flotation"] > 1.0


def test_drawdown_fades_with_distance() -> None:
    near = groundwater.drawdown_m(
        pumping_rate_l_s=20.0,
        transmissivity_m2_day=500.0,
        distance_m=10.0,
        radius_of_influence_m=300.0,
    )
    far = groundwater.drawdown_m(
        pumping_rate_l_s=20.0,
        transmissivity_m2_day=500.0,
        distance_m=200.0,
        radius_of_influence_m=300.0,
    )
    assert near > far > 0


def test_dewatering_neighbour_within_limit() -> None:
    result = groundwater.dewatering_neighbour_impact(
        soil_type="sand",
        pumping_rate_l_s=10.0,
        neighbour_distance_m=50.0,
        radius_of_influence_m=200.0,
        pumping_days=30.0,
        neighbour_settlement_limit_mm=25.0,
        recharge_share=0.0,
    )
    assert result["drawdown_m"] == 1.906
    assert result["neighbour_settlement_mm"] == 9.53
    assert result["state"] == "acceptable"


def test_dewatering_neighbour_over_limit() -> None:
    result = groundwater.dewatering_neighbour_impact(
        soil_type="silt",
        pumping_rate_l_s=10.0,
        neighbour_distance_m=50.0,
        radius_of_influence_m=200.0,
        pumping_days=30.0,
        neighbour_settlement_limit_mm=25.0,
        recharge_share=0.0,
    )
    assert result["state"] == "neighbour_settlement_over_limit"
