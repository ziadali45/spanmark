from __future__ import annotations

import pytest

from spanmark import biofouling


def test_growth_thickness_and_pier_drag() -> None:
    assert biofouling.growth_thickness_mm(years_since_cleaning=4.0) == pytest.approx(60.0)
    assert biofouling.growth_thickness_mm(years_since_cleaning=0.0) == pytest.approx(0.0)
    assert biofouling.pier_drag_kn(
        pier_diameter_m=2.0, submerged_depth_m=10.0, current_speed_m_s=2.0
    ) == pytest.approx(45.1)


def test_biofouling_assessment_states() -> None:
    blinded = biofouling.biofouling_assessment(
        pier_diameter_m=2.0,
        submerged_depth_m=10.0,
        current_speed_m_s=2.0,
        years_since_cleaning=4.0,
        drag_capacity_kn=60.0,
    )
    assert blinded["state"] == "inspection_blinded"
    assert blinded["fouled_diameter_m"] == pytest.approx(2.12)
    assert blinded["fouled_drag_kn"] == pytest.approx(47.81)
    assert blinded["drag_increase_pct"] == pytest.approx(6.01)
    light = biofouling.biofouling_assessment(
        pier_diameter_m=2.0,
        submerged_depth_m=10.0,
        current_speed_m_s=1.0,
        years_since_cleaning=1.0,
        drag_capacity_kn=60.0,
    )
    assert light["state"] == "growth_light"
    assert light["growth_thickness_mm"] == pytest.approx(15.0)
    exceeded = biofouling.biofouling_assessment(
        pier_diameter_m=1.0,
        submerged_depth_m=10.0,
        current_speed_m_s=3.0,
        years_since_cleaning=6.0,
        drag_capacity_kn=40.0,
    )
    assert exceeded["state"] == "drag_capacity_exceeded"
    assert exceeded["growth_weight_kn"] == pytest.approx(30.23)
