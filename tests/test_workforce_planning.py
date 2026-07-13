"""Tests for workforce planning."""

from spanmark.workforce_planning import inspector_demand, workforce_projection


def test_inspector_demand() -> None:
    result = inspector_demand(
        bridge_count=3000,
        inspections_per_bridge_per_year=0.5,
    )
    assert result["inspections_per_year"] == 1500.0
    assert result["inspector_fte_required"] == 10.0


def test_workforce_projection() -> None:
    result = workforce_projection(
        current_staff=100.0,
        annual_attrition_share=0.1,
        annual_recruitment=5.0,
        years=1,
    )
    assert result["projected_staff"] == 95.0
