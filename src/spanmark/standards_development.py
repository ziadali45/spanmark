"""Standards development: codes, revisions, and departures.

Design standards evolve with evidence. Revision
currency and departure rates state code health.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def standard_currency(
    *,
    years_since_revision: float,
    revision_cycle_years: float = 10.0,
    departures_per_year: float = 0.0,
) -> dict[str, Any]:
    """Whether a design standard needs revision.

    Age beyond cycle plus frequent departures state
    revision urgency.
    """
    require_nonnegative_fields(
        years_since_revision=years_since_revision,
        departures_per_year=departures_per_year,
    )
    require_positive_fields(revision_cycle_years=revision_cycle_years)
    overdue_years = years_since_revision - revision_cycle_years
    if overdue_years > 5.0 or departures_per_year > 20.0:
        state = "revision_urgent"
    elif overdue_years > 0.0:
        state = "revision_due"
    else:
        state = "standard_current"
    return {
        "state": state,
        "overdue_years": round(overdue_years, 4),
    }


def departure_assessment(
    *,
    departure_count: int,
    designs_total: int,
    approved_share: float,
) -> dict[str, Any]:
    """Departure rate from standard in bridge designs.

    Frequent departures signal standard misfit;
    approval share states governance.
    """
    require_positive_fields(designs_total=float(designs_total))
    require_nonnegative_fields(departure_count=float(departure_count))
    if not 0.0 <= approved_share <= 1.0:
        from spanmark.errors import ValidationError

        raise ValidationError("approved share must be in [0, 1]")
    departure_rate = departure_count / designs_total
    if approved_share < 1.0:
        state = "unapproved_departures_governance_failure"
    elif departure_rate > 0.3:
        state = "departure_rate_high_review_standard"
    else:
        state = "departures_controlled"
    return {
        "state": state,
        "departure_rate": round(departure_rate, 4),
    }
