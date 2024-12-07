"""Erosion screening tests."""

from __future__ import annotations

from spanmark import erosion


def test_bank_retreat_and_degradation() -> None:
    years = erosion.bank_retreat_years(distance_to_foundation_m=20.0, retreat_rate_m_year=0.5)
    assert years == 40.0
    result = erosion.degradation_assessment(
        bed_degradation_m=1.0,
        foundation_embedment_m=12.0,
        design_life_years=100.0,
        degradation_rate_m_year=0.02,
    )
    assert result["remaining_embedment_m"] == 9.0
    assert result["state"] == "acceptable"


def test_riprap_sizing() -> None:
    result = erosion.riprap_stability(stone_diameter_m=0.6, flow_velocity_m_s=3.0)
    assert result["required_diameter_m"] > 0
    small = erosion.riprap_stability(stone_diameter_m=0.1, flow_velocity_m_s=5.0)
    assert small["state"] == "stone_undersized"
