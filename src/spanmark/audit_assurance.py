"""Audit assurance: findings, actions, and closure.

Internal audit tests bridge management controls.
Finding severity and action closure state control
environment.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields


def audit_opinion(
    *,
    critical_findings: int,
    major_findings: int,
    minor_findings: int,
) -> dict[str, Any]:
    """Overall audit opinion from finding severity mix.

    Critical findings cap the opinion regardless of
    minor finding count.
    """
    require_nonnegative_fields(
        critical_findings=float(critical_findings),
        major_findings=float(major_findings),
        minor_findings=float(minor_findings),
    )
    if critical_findings > 0:
        opinion = "no_assurance"
    elif major_findings > 3:
        opinion = "limited_assurance"
    elif major_findings > 0 or minor_findings > 10:
        opinion = "reasonable_assurance"
    else:
        opinion = "substantial_assurance"
    return {
        "state": "opinion_issued",
        "audit_opinion": opinion,
        "total_findings": critical_findings + major_findings + minor_findings,
    }


def action_closure(
    *,
    actions_due: int,
    actions_closed_on_time: int,
    actions_overdue: int,
) -> dict[str, Any]:
    """Audit action closure performance.

    Overdue actions signal management grip; on-time
    share states follow-through.
    """
    require_nonnegative_fields(
        actions_due=float(actions_due),
        actions_closed_on_time=float(actions_closed_on_time),
        actions_overdue=float(actions_overdue),
    )
    if actions_closed_on_time + actions_overdue > actions_due:
        raise ValidationError("closed plus overdue cannot exceed due")
    on_time_share = actions_closed_on_time / actions_due if actions_due else 1.0
    if actions_overdue > 5:
        state = "actions_overdue_escalate"
    elif on_time_share < 0.8:
        state = "action_closure_lagging"
    else:
        state = "action_closure_healthy"
    return {
        "state": state,
        "on_time_share": round(on_time_share, 4),
    }
