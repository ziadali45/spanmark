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


def test_investment_outlook_combines_programmes(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    result = outlook.investment_outlook(store, fiscal_year=2026)
    assert result["routine_inspection_cents"] == 740_000
    assert result["renewal_candidates"] == 0
    empty = outlook.budget_outlook(store, fiscal_year=2030)
    assert empty["allocated_cents"] == 0
    assert empty["backlog_covered"] is False
