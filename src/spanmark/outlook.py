"""Forward outlook: known commitments against future budgets."""

from __future__ import annotations

from typing import Any

from spanmark import inspection_cost, renewal
from spanmark.store import Store
from spanmark.validation import (
    require_cents,
    require_finite_range,
    require_int_range,
    state_result,
)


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


def _backlog_inputs(
    backlog_cents: int, committed_share: float, backlog_growth_pct: float, *, committed_max: float
) -> tuple[float, float, float]:
    """Backlog, committed share, and growth rate, bounded once.

    The projection and its inverse must argue about the same
    backlog, so both validate through here; only the inverse
    caps the committed share below one, where grossing up
    would divide by nothing.
    """
    backlog = float(require_cents(backlog_cents, "backlog_cents"))
    committed = require_finite_range(committed_share, "committed_share", 0.0, committed_max)
    growth = require_finite_range(backlog_growth_pct, "backlog_growth_pct", -50.0, 100.0) / 100.0
    return backlog, committed, growth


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
    backlog, committed, growth = _backlog_inputs(
        backlog_cents, committed_share, backlog_growth_pct, committed_max=1.0
    )
    budget = float(require_cents(annual_budget_cents, "annual_budget_cents"))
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


def required_budget(
    *,
    backlog_cents: int,
    backlog_growth_pct: float,
    committed_share: float,
    target_years: int,
    current_budget_cents: int,
) -> dict[str, Any]:
    """Annual budget that clears the backlog in exactly the target years.

    The projection walks forward from a stated budget; a
    funding bid needs the inverse. Each year's available
    share retires backlog that would otherwise have grown
    for the remaining years, so the required available sum
    is the grown backlog divided by the growth-weighted
    count of payment years, grossed up for the committed
    share that never reaches the backlog at all.
    """
    backlog, committed, growth = _backlog_inputs(
        backlog_cents, committed_share, backlog_growth_pct, committed_max=0.99
    )
    target = require_int_range(target_years, "target_years", 1, 50)
    current = float(require_cents(current_budget_cents, "current_budget_cents"))
    grown = backlog * (1.0 + growth) ** target
    payment_weight = sum((1.0 + growth) ** year for year in range(target))
    available = grown / payment_weight if payment_weight else 0.0
    required = available / (1.0 - committed)
    uplift = (required - current) / current if current else 0.0
    if backlog == 0.0:
        verdict = "no_backlog_to_clear"
    elif required <= current:
        verdict = "current_budget_clears_in_target"
    elif uplift <= 0.25:
        verdict = "modest_uplift_clears_in_target"
    else:
        verdict = "major_uplift_needed_for_target"
    return state_result(
        verdict,
        required_available_cents=round(available),
        required_budget_cents=round(required),
        current_budget_cents=round(current),
        uplift_share=round(uplift, 4),
        target_years=target,
    )


def funding_ramp(
    *,
    backlog_cents: int,
    starting_budget_cents: int,
    budget_ramp_pct: float,
    committed_share: float,
    backlog_growth_pct: float,
    horizon_years: int,
) -> dict[str, Any]:
    """Clearance year when the budget itself ramps each year.

    A flat budget that never clears a growing backlog is
    not the only funding shape on offer: settlements often
    promise a percentage uplift a year. Compounding the
    budget while the backlog compounds against it names
    whether the ramp ever catches up, and the cumulative
    available sum spent by the clearance year, which is
    the figure a multi-year settlement actually commits.
    """
    backlog, committed, growth = _backlog_inputs(
        backlog_cents, committed_share, backlog_growth_pct, committed_max=1.0
    )
    budget = float(require_cents(starting_budget_cents, "starting_budget_cents"))
    ramp = require_finite_range(budget_ramp_pct, "budget_ramp_pct", -50.0, 100.0) / 100.0
    horizon = require_int_range(horizon_years, "horizon_years", 1, 50)
    cleared_in = 0 if backlog == 0.0 else None
    cumulative_available = 0.0
    peak_backlog = backlog
    for year in range(1, horizon + 1):
        if cleared_in is not None:
            break
        available = budget * (1.0 + ramp) ** (year - 1) * (1.0 - committed)
        cumulative_available += available
        backlog = backlog * (1.0 + growth) - available
        peak_backlog = max(peak_backlog, backlog)
        if backlog <= 0.0:
            cleared_in = year
    if cleared_in == 0:
        verdict = "no_backlog_to_clear"
    elif cleared_in is not None:
        verdict = "ramp_clears_backlog"
    elif ramp > growth:
        verdict = "ramp_catching_up_beyond_horizon"
    else:
        verdict = "ramp_never_catches_backlog"
    return state_result(
        verdict,
        cleared_in_years=cleared_in,
        cumulative_available_cents=round(cumulative_available),
        peak_backlog_cents=round(max(peak_backlog, 0.0)),
        backlog_after_horizon_cents=round(max(backlog, 0.0)),
    )
