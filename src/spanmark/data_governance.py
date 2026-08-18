"""Data governance: bridge record quality and retention.

Asset decisions rest on record quality.
Completeness, accuracy, and retention state data
trust.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def record_quality_score(
    *,
    completeness_share: float,
    accuracy_share: float,
    timeliness_share: float,
) -> dict[str, Any]:
    """Composite bridge record quality score.

    Complete, accurate, current records support
    decisions; weak dimensions drag trust.
    """
    for value in (completeness_share, accuracy_share, timeliness_share):
        if not 0.0 <= value <= 1.0:
            raise ValidationError("shares must be in [0, 1]")
    score = 0.4 * completeness_share + 0.4 * accuracy_share + 0.2 * timeliness_share
    weakest = min(completeness_share, accuracy_share, timeliness_share)
    if score > 0.9 and weakest > 0.8:
        state = "data_decision_grade"
    elif score > 0.7:
        state = "data_usable_with_caution"
    else:
        state = "data_poor_remediate_before_decisions"
    return {
        "state": state,
        "quality_score": round(score, 4),
        "weakest_dimension": round(weakest, 4),
    }


def retention_compliance(
    *,
    records_due_review: int,
    records_reviewed: int,
    retention_years: float = 25.0,
) -> dict[str, Any]:
    """Record retention review compliance.

    Overdue reviews risk unlawful retention or
    premature destruction of safety records.
    """
    require_nonnegative_fields(
        records_due_review=float(records_due_review),
        records_reviewed=float(records_reviewed),
    )
    require_positive_fields(retention_years=retention_years)
    if records_reviewed > records_due_review:
        raise ValidationError("reviewed cannot exceed due")
    compliance = records_reviewed / records_due_review if records_due_review else 1.0
    if compliance >= 0.95:
        state = "retention_compliant"
    elif compliance >= 0.8:
        state = "retention_backlog_clearing"
    else:
        state = "retention_non_compliant"
    return {
        "state": state,
        "compliance_share": round(compliance, 4),
        "records_outstanding": records_due_review - records_reviewed,
    }
