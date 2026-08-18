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


def test_dewatering_flow_bands() -> None:
    large = dewatering_flow(
        permeability_m_per_second=1e-3, drawdown_m=5.0, excavation_radius_m=10.0
    )
    assert large["flow_litres_per_second"] > 50.0
    assert large["state"] == "dewatering_flow_large_treatment_needed"
    material = dewatering_flow(
        permeability_m_per_second=2e-4, drawdown_m=5.0, excavation_radius_m=10.0
    )
    assert 10.0 < material["flow_litres_per_second"] < 50.0
    assert material["state"] == "dewatering_flow_material"
    small = dewatering_flow(
        permeability_m_per_second=1e-5, drawdown_m=5.0, excavation_radius_m=10.0
    )
    assert small["state"] == "dewatering_flow_small"


def test_drawdown_settlement_bands() -> None:
    damage = drawdown_settlement(drawdown_m=3.0, compressible_thickness_m=5.0)
    assert damage["settlement_mm"] == 73.575
    assert damage["state"] == "settlement_damage_risk_recharge_needed"
    monitor = drawdown_settlement(drawdown_m=1.0, compressible_thickness_m=3.0)
    assert monitor["settlement_mm"] == 14.715
    assert monitor["state"] == "settlement_monitor_neighbours"
    minor = drawdown_settlement(drawdown_m=0.5, compressible_thickness_m=2.0)
    assert minor["settlement_mm"] == 4.905
    assert minor["state"] == "settlement_minor"
