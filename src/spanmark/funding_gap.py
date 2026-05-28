"""Funding gap: steady-state need against actual budget.

Holding condition steady costs a calculable annual
sum. Gap analysis states the backlog trajectory
when funding falls short year after year.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def backlog_trajectory(
    *,
    initial_backlog: float,
    annual_need: float,
    annual_funding: float,
    years: int,
    deterioration_rate: float = 0.03,
) -> dict[str, Any]:
    """Backlog growth when funding trails steady-state need.

    Unfunded need joins the backlog and deteriorates
    faster there; the trajectory states backlog at
    horizon and years until it doubles.
    """
    require_nonnegative_fields(initial_backlog=initial_backlog, annual_funding=annual_funding)
    require_positive_fields(annual_need=annual_need)
    if years < 1 or deterioration_rate < 0.0:
        raise ValidationError("years positive, rate nonnegative")
    backlog = initial_backlog
    doubling_year: int | None = None
    for year in range(1, years + 1):
        backlog = backlog * (1.0 + deterioration_rate) + max(annual_need - annual_funding, 0.0)
        if doubling_year is None and initial_backlog > 0.0 and backlog >= 2.0 * initial_backlog:
            doubling_year = year
    funding_share = annual_funding / annual_need
    if funding_share >= 1.0:
        state = "funding_meets_steady_state"
    elif funding_share >= 0.8:
        state = "funding_gap_manageable"
    else:
        state = "funding_gap_backlog_growing"
    return {
        "state": state,
        "backlog_at_horizon": round(backlog, 4),
        "funding_share_of_need": round(funding_share, 4),
        "doubling_year": doubling_year,
    }
