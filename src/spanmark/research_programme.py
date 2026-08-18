"""Research programme: trials, dissemination, and uptake.

Research only pays when findings change practice.
Trial completion and adoption state programme
value.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def research_portfolio(
    *,
    projects_total: int,
    projects_on_track: int,
    budget_spent_share: float,
    time_elapsed_share: float,
) -> dict[str, Any]:
    """Research portfolio health from delivery and spend.

    Spend ahead of time with projects off track
    states intervention need.
    """
    require_positive_fields(projects_total=float(projects_total))
    require_nonnegative_fields(projects_on_track=float(projects_on_track))
    for value in (budget_spent_share, time_elapsed_share):
        if not 0.0 <= value <= 1.0:
            from spanmark.errors import ValidationError

            raise ValidationError("shares must be in [0, 1]")
    on_track_share = projects_on_track / projects_total
    spend_variance = budget_spent_share - time_elapsed_share
    if on_track_share < 0.6 or spend_variance > 0.2:
        state = "portfolio_intervention_needed"
    elif on_track_share < 0.8:
        state = "portfolio_watch"
    else:
        state = "portfolio_healthy"
    return {
        "state": state,
        "on_track_share": round(on_track_share, 4),
        "spend_variance_share": round(spend_variance, 4),
    }


def findings_uptake(
    *,
    findings_published: int,
    findings_adopted: int,
    years_since_publication: float,
) -> dict[str, Any]:
    """Adoption rate of research findings into practice.

    Published but unadopted findings waste funding;
    uptake rate states dissemination effectiveness.
    """
    require_positive_fields(findings_published=float(findings_published))
    require_nonnegative_fields(
        findings_adopted=float(findings_adopted),
        years_since_publication=years_since_publication,
    )
    uptake = findings_adopted / findings_published
    if uptake >= 0.7:
        state = "uptake_strong"
    elif uptake >= 0.4:
        state = "uptake_moderate_disseminate_more"
    else:
        state = "uptake_poor_review_relevance"
    return {
        "state": state,
        "uptake_share": round(uptake, 4),
    }
