"""Deterioration models: condition states over decades.

Elements move between condition states at rates
inspection history estimates. Markov projection
states future condition mix and when intervention
share crosses policy thresholds.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError


def project_condition(
    *,
    initial_shares: list[float],
    transition: list[list[float]],
    years: int,
) -> dict[str, Any]:
    """Project condition-state shares through a Markov chain.

    Each year redistributes shares by the transition
    matrix; rows must sum to one so condition is
    conserved while it degrades.
    """
    states = len(initial_shares)
    if states < 2 or len(transition) != states:
        raise ValidationError("shares and transition matrix must align")
    if years < 0:
        raise ValidationError("years must not be negative")
    for row in transition:
        if len(row) != states or abs(sum(row) - 1.0) > 1e-6:
            raise ValidationError("transition rows must sum to one")
    if abs(sum(initial_shares) - 1.0) > 1e-6:
        raise ValidationError("initial shares must sum to one")
    shares = list(initial_shares)
    history = [list(shares)]
    for _ in range(years):
        shares = [
            sum(shares[source] * transition[source][target] for source in range(states))
            for target in range(states)
        ]
        history.append(list(shares))
    worst_share = shares[-1]
    if worst_share > 0.2:
        state = "condition_mix_poor"
    elif worst_share > 0.1:
        state = "condition_mix_declining"
    else:
        state = "condition_mix_held"
    return {
        "state": state,
        "final_shares": [round(share, 6) for share in shares],
        "worst_state_share": round(worst_share, 6),
        "years_projected": years,
    }


def years_until_threshold(
    *,
    initial_shares: list[float],
    transition: list[list[float]],
    worst_share_threshold: float = 0.15,
    max_years: int = 100,
) -> dict[str, Any]:
    """First year worst-state share crosses the threshold.

    Policy triggers intervention when poor condition
    share passes a line; the crossing year states
    how long current funding rates can hold.
    """
    if not 0.0 < worst_share_threshold < 1.0 or max_years < 1:
        raise ValidationError("threshold in (0, 1), horizon positive")
    for year in range(max_years + 1):
        projection = project_condition(
            initial_shares=initial_shares, transition=transition, years=year
        )
        if projection["worst_state_share"] >= worst_share_threshold:
            return {
                "state": "threshold_crossed",
                "crossing_year": year,
                "worst_state_share": projection["worst_state_share"],
            }
    return {
        "state": "threshold_not_crossed_in_horizon",
        "crossing_year": None,
        "worst_state_share": projection["worst_state_share"],
    }
