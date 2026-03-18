"""Tests for defect triage ordering."""

from spanmark.defect_triage import OpenDefect, triage_order, triage_score


def _defect(code: str, severity: int, vehicles: int) -> OpenDefect:
    return OpenDefect(
        code=code,
        severity=severity,
        exposure_vehicles_per_day=vehicles,
        growth_mm_per_year=1.0,
        age_days=365,
        estimated_repair_cents=1_000_000,
    )


def test_triage_score() -> None:
    assert triage_score(_defect("D1", 5, 10_000)) == 61.0


def test_triage_order() -> None:
    result = triage_order([_defect("D2", 2, 100), _defect("D1", 5, 10_000)])
    assert result["repair_order"] == ["D1", "D2"]
    assert result["immediate"] == ["D1"]
    assert result["state"] == "immediate_repairs_waiting"


def test_budget_constrained_selection() -> None:
    from spanmark.defect_triage import budget_constrained_selection

    defects = [_defect("D1", 5, 10_000), _defect("D2", 2, 100), _defect("D3", 3, 100)]
    result = budget_constrained_selection(defects, budget_cents=2_000_000)
    assert result["selected_codes"] == ["D1", "D3"]
    assert result["deferred_codes"] == ["D2"]
    assert result["state"] == "budget_defers_lower_risk_repairs"
