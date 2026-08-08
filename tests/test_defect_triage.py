"""Tests for defect triage ordering."""

import pytest

from spanmark.defect_triage import (
    OpenDefect,
    budget_constrained_selection,
    escalation_forecast,
    triage_order,
    triage_score,
)
from spanmark.errors import ValidationError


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
    defects = [_defect("D1", 5, 10_000), _defect("D2", 2, 100), _defect("D3", 3, 100)]
    result = budget_constrained_selection(defects, budget_cents=2_000_000)
    assert result["selected_codes"] == ["D1", "D3"]
    assert result["deferred_codes"] == ["D2"]
    assert result["state"] == "budget_defers_lower_risk_repairs"


def test_escalation_forecast() -> None:
    growing = OpenDefect(
        code="D9",
        severity=4,
        exposure_vehicles_per_day=50_000,
        growth_mm_per_year=3.0,
        age_days=730,
        estimated_repair_cents=5_000_000,
    )
    result = escalation_forecast([growing, _defect("D2", 2, 100)])
    assert result["escalating_codes"] == ["D9"]
    assert result["state"] == "defects_escalating_into_immediate_band"


def test_open_defect_validation() -> None:
    with pytest.raises(ValidationError, match="code must not be blank"):
        _defect(" ", 3, 100)
    with pytest.raises(ValidationError, match=r"severity 6 outside"):
        _defect("D1", 6, 100)


def test_triage_order_bands() -> None:
    programme = triage_order([_defect("D4", 4, 20_000)])
    assert programme["scores"]["D4"] == 58.6
    assert programme["this_programme"] == ["D4"]
    assert programme["state"] == "programme_repairs_waiting"
    monitor = triage_order([_defect("D2", 2, 100)])
    assert monitor["monitor"] == ["D2"]
    assert monitor["state"] == "defects_monitor_only"
    empty = triage_order([])
    assert empty["repair_order"] == []
    assert empty["total_repair_cents"] == 0
    assert empty["state"] == "no_open_defects"


def test_budget_selection_bands() -> None:
    unfunded = budget_constrained_selection([_defect("D1", 5, 10_000)], budget_cents=500_000)
    assert unfunded["selected_codes"] == []
    assert unfunded["immediate_deferred_codes"] == ["D1"]
    assert unfunded["risk_covered_share"] == 0.0
    assert unfunded["state"] == "budget_leaves_immediate_repairs_unfunded"
    covers = budget_constrained_selection(
        [_defect("D1", 5, 10_000), _defect("D2", 2, 100)], budget_cents=10_000_000
    )
    assert covers["spent_cents"] == 2_000_000
    assert covers["remaining_cents"] == 8_000_000
    assert covers["risk_covered_share"] == 1.0
    assert covers["state"] == "budget_covers_all_open_defects"
    with pytest.raises(ValidationError, match="budget must not be negative"):
        budget_constrained_selection([], budget_cents=-1)


def test_escalation_forecast_bands() -> None:
    calm = escalation_forecast([_defect("D2", 2, 100)])
    assert calm["escalating_codes"] == []
    assert calm["state"] == "no_escalation_within_horizon"
    empty = escalation_forecast([])
    assert empty["escalating_count"] == 0
    assert empty["state"] == "no_open_defects"
    with pytest.raises(ValidationError, match=r"horizon_years must be in"):
        escalation_forecast([], horizon_years=0.0)
