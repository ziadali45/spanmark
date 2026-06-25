"""Tests for hydrogeology."""

from spanmark.hydrogeology import dewatering_flow, drawdown_settlement


def test_dewatering_flow() -> None:
    result = dewatering_flow(
        permeability_m_per_second=1e-5,
        drawdown_m=5.0,
        excavation_radius_m=10.0,
    )
    assert result["flow_litres_per_second"] > 0.0


def test_drawdown_settlement() -> None:
    result = drawdown_settlement(drawdown_m=3.0, compressible_thickness_m=5.0)
    assert result["stress_increase_kpa"] == 29.43
