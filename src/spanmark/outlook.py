"""Forward outlook: known commitments against future budgets."""

from __future__ import annotations

from typing import Any

from spanmark import inspection_cost, renewal
from spanmark.store import Store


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
    committed_cents = int(committed["committed_cents"]) if committed else 0
    backlog_cents = int(backlog["backlog_cents"]) if backlog else 0
    return {
        "fiscal_year": fiscal_year,
        "allocated_cents": allocated,
        "committed_cents": committed_cents,
        "spent_cents": int(committed["spent_cents"]) if committed else 0,
        "remaining_cents": allocated - committed_cents,
        "backlog_cents": backlog_cents,
        "open_defects": int(backlog["open_defects"]) if backlog else 0,
        "backlog_covered": allocated - committed_cents >= backlog_cents,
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
