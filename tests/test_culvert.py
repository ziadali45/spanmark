"""Culvert inlet/outlet control screening."""

from __future__ import annotations

import pytest

from spanmark import culvert
from spanmark.errors import ValidationError


def test_barrel_area_and_inlet_capacity() -> None:
    assert culvert.barrel_area_m2(2.0) == 3.1416
    assert culvert.inlet_capacity_m3_s(diameter_m=2.0, headwater_m=1.0) == 8.349


def test_outlet_capacity_manning_full_bore() -> None:
    capacity = culvert.outlet_capacity_m3_s(diameter_m=2.0, slope_m_per_m=0.01, roughness_n=0.013)
    assert capacity == 15.22


def test_assessment_governed_by_inlet() -> None:
    answer = culvert.culvert_assessment(
        diameter_m=2.0,
        design_flow_m3_s=6.0,
        headwater_m=1.0,
        slope_m_per_m=0.01,
        roughness_n=0.013,
        blockage_pct=0.0,
    )
    assert answer["control"] == "inlet"
    assert answer["governing_capacity_m3_s"] == 8.349
    assert answer["headwater_ratio"] == 0.5
    assert answer["state"] == "adequate"


def test_blockage_makes_barrel_undersized() -> None:
    answer = culvert.culvert_assessment(
        diameter_m=2.0,
        design_flow_m3_s=6.0,
        headwater_m=1.0,
        slope_m_per_m=0.01,
        roughness_n=0.013,
        blockage_pct=50.0,
    )
    assert answer["governing_capacity_m3_s"] == 4.175
    assert answer["state"] == "undersized"


def test_culvert_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        culvert.barrel_area_m2(0.0)
    with pytest.raises(ValidationError):
        culvert.culvert_assessment(
            diameter_m=2.0,
            design_flow_m3_s=6.0,
            headwater_m=1.0,
            slope_m_per_m=0.01,
            roughness_n=0.013,
            blockage_pct=99.0,
        )
