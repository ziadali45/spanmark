"""Asset strategy: intervention timing across the stock.

Strategy balances condition, risk, and funding
over decades. Intervention windows state optimal
timing.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def intervention_window(
    *,
    condition_index: float,
    deterioration_per_year: float,
    intervention_threshold: float = 60.0,
    failure_threshold: float = 40.0,
) -> dict[str, Any]:
    """Optimal intervention window from condition decay.

    Years to threshold and failure state planning
    window before costs escalate.
    """
    require_positive_fields(
        condition_index=condition_index,
        deterioration_per_year=deterioration_per_year,
    )
    require_nonnegative_fields(
        intervention_threshold=intervention_threshold,
        failure_threshold=failure_threshold,
    )
    threshold_gap = condition_index - intervention_threshold
    years_to_threshold = max(threshold_gap / deterioration_per_year, 0.0)
    years_to_failure = max((condition_index - failure_threshold) / deterioration_per_year, 0.0)
    window = years_to_failure - years_to_threshold
    if years_to_threshold <= 0.0:
        state = "intervention_due_now"
    elif years_to_threshold <= 5.0:
        state = "intervention_plan_within_five_years"
    else:
        state = "intervention_long_term_monitor"
    return {
        "state": state,
        "years_to_threshold": round(years_to_threshold, 4),
        "years_to_failure": round(years_to_failure, 4),
        "window_years": round(window, 4),
    }


def strategy_scenario(
    *,
    annual_budget: float,
    steady_state_need: float,
    backlog: float,
    years: int = 10,
) -> dict[str, Any]:
    """Backlog outcome under a funding scenario.

    Budget against steady need states whether
    backlog clears or grows over the strategy period.
    """
    require_positive_fields(annual_budget=annual_budget, steady_state_need=steady_state_need)
    require_nonnegative_fields(backlog=backlog)
    require_positive_fields(years=float(years))
    annual_surplus = annual_budget - steady_state_need
    backlog_at_horizon = max(backlog - annual_surplus * years, 0.0)
    years_to_clear = backlog / annual_surplus if annual_surplus > 0.0 else float("inf")
    if annual_surplus <= 0.0:
        state = "backlog_growing_underfunded"
    elif years_to_clear <= years:
        state = "backlog_clears_within_strategy"
    else:
        state = "backlog_reducing_slowly"
    return {
        "state": state,
        "backlog_at_horizon": round(backlog_at_horizon, 4),
        "years_to_clear": round(years_to_clear, 4) if years_to_clear != float("inf") else None,
    }
