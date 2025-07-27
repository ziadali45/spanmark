from __future__ import annotations

from spanmark import demo, outlook
from spanmark.store import Store
from tests.conftest import ACTOR


def test_demo_budget_outlook(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    result = outlook.budget_outlook(store, fiscal_year=2026)
    assert result["allocated_cents"] == 50_000_000
    assert result["remaining_cents"] == 50_000_000
    assert result["backlog_cents"] == 850_000
    assert result["backlog_covered"] is True


def test_funding_gap_clears_at_available_share() -> None:
    result = outlook.funding_gap_projection(
        backlog_cents=1000,
        annual_budget_cents=400,
        committed_share=0.5,
        backlog_growth_pct=0.0,
        horizon_years=10,
    )
    assert result["annual_available_cents"] == 200
    assert result["cleared_in_years"] == 5
    assert result["backlog_after_horizon_cents"] == 0
    assert result["gap_widening"] is False


def test_funding_gap_widens_when_growth_outruns_budget() -> None:
    result = outlook.funding_gap_projection(
        backlog_cents=1000,
        annual_budget_cents=200,
        committed_share=0.5,
        backlog_growth_pct=20.0,
        horizon_years=5,
    )
    assert result["cleared_in_years"] is None
    assert result["gap_widening"] is True
    assert result["backlog_after_horizon_cents"] > 1000


def test_investment_outlook_combines_programmes(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    result = outlook.investment_outlook(store, fiscal_year=2026)
    assert result["routine_inspection_cents"] == 740_000
    assert result["renewal_candidates"] == 0
    empty = outlook.budget_outlook(store, fiscal_year=2030)
    assert empty["allocated_cents"] == 0
    assert empty["backlog_covered"] is False
