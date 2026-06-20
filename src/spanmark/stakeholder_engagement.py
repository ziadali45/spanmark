"""Stakeholder engagement: consultation and support.

Bridge schemes succeed with public consent.
Consultation reach, support share, and objection
themes state engagement health.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def consultation_reach(
    *,
    households_notified: int,
    responses_received: int,
    affected_households: int,
) -> dict[str, Any]:
    """Consultation coverage and response rate.

    Notification coverage of affected households and
    response rate state whether consultation heard
    the people who matter.
    """
    require_positive_fields(
        households_notified=float(households_notified),
        affected_households=float(affected_households),
    )
    require_nonnegative_fields(responses_received=float(responses_received))
    coverage = households_notified / affected_households
    response_rate = responses_received / households_notified
    if coverage < 0.8:
        state = "consultation_coverage_incomplete"
    elif response_rate < 0.05:
        state = "consultation_response_thin"
    else:
        state = "consultation_adequate"
    return {
        "state": state,
        "coverage_share": round(coverage, 4),
        "response_rate": round(response_rate, 4),
    }


def support_balance(
    *,
    support_count: int,
    oppose_count: int,
    neutral_count: int = 0,
) -> dict[str, Any]:
    """Support balance among consultation respondents.

    Net support share states political risk; close
    balances demand design changes, not louder
    publicity.
    """
    for count in (support_count, oppose_count, neutral_count):
        if count < 0:
            raise ValidationError("counts must not be negative")
    total = support_count + oppose_count + neutral_count
    if total == 0:
        raise ValidationError("at least one response is required")
    support_share = support_count / total
    oppose_share = oppose_count / total
    net = support_share - oppose_share
    if net > 0.2:
        state = "support_clear_majority"
    elif net < -0.2:
        state = "opposition_clear_majority_redesign"
    else:
        state = "support_contested"
    return {
        "state": state,
        "support_share": round(support_share, 4),
        "oppose_share": round(oppose_share, 4),
        "net_support": round(net, 4),
    }
