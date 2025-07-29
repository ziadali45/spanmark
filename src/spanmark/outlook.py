"""Forward outlook: known commitments against future budgets."""

from __future__ import annotations

from typing import Any

from spanmark import inspection_cost, renewal
from spanmark.store import Store
from spanmark.validation import require_cents, require_finite_range, require_int_range


def _row_int(row: dict[str, Any] | None, key: str) -> int:
    """An aggregate column as int, zero when the query found no row."""
    return int(row[key]) if row else 0


def budget_outlook(store: Store, *, fiscal_year: int) -> dict[str, Any]:
    budgets = store.fetch_all(
        """
        SELECT category, allocated_cents FROM budgets
        WHERE fiscal_year = ? ORDER BY category
        """,
        (fiscal_year,),
    )
    committed = store.fetch_one(
        """
        SELECT COALESCE(SUM(w.estimated_cents), 0) AS committed_cents,
               COALESCE(SUM(w.actual_cents), 0) AS spent_cents,
               COUNT(*) AS orders
        FROM work_orders w JOIN budgets b ON b.id = w.budget_id
        WHERE b.fiscal_year = ?
          AND w.status IN ('approved', 'scheduled', 'in_progress', 'completed')
        """,
        (fiscal_year,),
    )
    backlog = store.fetch_one(
        """
        SELECT COALESCE(SUM(estimated_cost_cents), 0) AS backlog_cents,
               COUNT(*) AS open_defects
        FROM defects WHERE status IN ('open', 'monitor', 'repair_planned')
        """
    )
    allocated = sum(int(row["allocated_cents"]) for row in budgets)
    committed_cents = _row_int(committed, "committed_cents")
    backlog_cents = _row_int(backlog, "backlog_cents")
    remaining = allocated - committed_cents
    return {
        "fiscal_year": fiscal_year,
        "allocated_cents": allocated,
        "committed_cents": committed_cents,
        "spent_cents": _row_int(committed, "spent_cents"),
        "remaining_cents": remaining,
        "backlog_cents": backlog_cents,
        "open_defects": _row_int(backlog, "open_defects"),
        "backlog_covered": remaining >= backlog_cents,
        "budgets": budgets,
    }


def investment_outlook(store: Store, *, fiscal_year: int) -> dict[str, Any]:
    outlook = budget_outlook(store, fiscal_year=fiscal_year)
    inspections = inspection_cost.programme_cost(store, kind="routine")
    renewals = renewal.renewal_programme(store, horizon_years=10)
    return {
        **outlook,
        "routine_inspection_cents": inspections["total_estimated_cents"],
        "renewal_candidates": renewals["candidates"],
        "renewal_estimated_cents": renewals["total_estimated_cents"],
    }


def funding_gap_projection(
    *,
    backlog_cents: int,
    annual_budget_cents: int,
    committed_share: float,
    backlog_growth_pct: float,
    horizon_years: int,
) -> dict[str, Any]:
    """Years for the uncommitted budget to clear the backlog.

    Only the uncommitted share of each year's budget can
    attack the backlog, and the backlog itself grows as new
    defects arrive and old ones worsen. Walking year by
    year states the clearance year, or that the gap widens
    forever at the stated funding level — the two answers a
    funding bid actually needs.
    """
    backlog = float(require_cents(backlog_cents, "backlog_cents"))
    budget = float(require_cents(annual_budget_cents, "annual_budget_cents"))
    committed = require_finite_range(committed_share, "committed_share", 0.0, 1.0)
    growth = require_finite_range(backlog_growth_pct, "backlog_growth_pct", -50.0, 100.0) / 100.0
    horizon = require_int_range(horizon_years, "horizon_years", 1, 50)
    available = budget * (1.0 - committed)
    years = []
    cleared_in = 0 if backlog == 0.0 else None
    for year in range(1, horizon + 1):
        if cleared_in is not None:
            break
        backlog = backlog * (1.0 + growth) - available
        years.append({"year": year, "backlog_cents": round(max(backlog, 0.0))})
        if backlog <= 0.0:
            cleared_in = year
    return {
        "annual_available_cents": round(available),
        "cleared_in_years": cleared_in,
        "backlog_after_horizon_cents": years[-1]["backlog_cents"] if years else 0,
        "gap_widening": cleared_in is None and available <= backlog * growth,
        "years": years,
    }
