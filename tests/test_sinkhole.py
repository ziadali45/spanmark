from __future__ import annotations

import pytest

from spanmark import sinkhole


def test_arch_capacity_arithmetic() -> None:
    assert sinkhole.arch_capacity_kpa(
        cover_depth_m=3.0, cavity_span_m=4.0, soil_unit_weight_kn_m3=18.0
    ) == pytest.approx(40.5)
    assert sinkhole.arch_capacity_kpa(
        cover_depth_m=1.0, cavity_span_m=6.0, soil_unit_weight_kn_m3=18.0
    ) == pytest.approx(3.0)


def test_sinkhole_assessment_states() -> None:
    stable = sinkhole.sinkhole_assessment(
        cover_depth_m=3.0,
        cavity_span_m=4.0,
        soil_unit_weight_kn_m3=18.0,
        traffic_surcharge_kpa=25.0,
        dip_depth_mm=40.0,
        dip_growth_mm_month=2.0,
    )
    assert stable["state"] == "arch_stable"
    assert stable["capacity_margin_kpa"] == pytest.approx(15.5)
    overloaded = sinkhole.sinkhole_assessment(
        cover_depth_m=1.0,
        cavity_span_m=6.0,
        soil_unit_weight_kn_m3=18.0,
        traffic_surcharge_kpa=25.0,
        dip_depth_mm=120.0,
        dip_growth_mm_month=9.0,
    )
    assert overloaded["state"] == "arch_overloaded"
    assert overloaded["cover_ratio"] == pytest.approx(0.167)
    growing = sinkhole.sinkhole_assessment(
        cover_depth_m=4.0,
        cavity_span_m=4.0,
        soil_unit_weight_kn_m3=18.0,
        traffic_surcharge_kpa=25.0,
        dip_depth_mm=60.0,
        dip_growth_mm_month=8.0,
    )
    assert growing["state"] == "dip_growing"
    assert growing["months_of_dip_growth"] == pytest.approx(7.5)
