"""Handover: health and safety file and as-built records.

Maintenance inherits what handover documents.
Record completeness and defect liability state
whether the asset can be managed safely.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def record_completeness(
    *,
    required_documents: int,
    received_documents: int,
    critical_missing: int = 0,
) -> dict[str, Any]:
    """As-built record completeness at handover.

    Missing bearing schedules or prestress records
    cripple future maintenance however complete the
    rest of the file.
    """
    require_positive_fields(required_documents=float(required_documents))
    require_nonnegative_fields(
        received_documents=float(received_documents),
        critical_missing=float(critical_missing),
    )
    if received_documents > required_documents:
        raise ValidationError("received cannot exceed required")
    completeness = received_documents / required_documents
    if critical_missing > 0:
        state = "critical_records_missing_handover_blocked"
    elif completeness < 0.95:
        state = "records_incomplete"
    else:
        state = "handover_records_complete"
    return {
        "state": state,
        "completeness_share": round(completeness, 4),
        "documents_outstanding": required_documents - received_documents,
    }


def defect_liability(
    *,
    defects_reported: int,
    defects_rectified: int,
    months_remaining: float,
) -> dict[str, Any]:
    """Defect liability period rectification status.

    Unrectified defects at period end become the
    maintainer's cost; burn-down rate states
    whether clearance is achievable.
    """
    require_nonnegative_fields(
        defects_reported=float(defects_reported),
        defects_rectified=float(defects_rectified),
        months_remaining=months_remaining,
    )
    outstanding = defects_reported - defects_rectified
    if outstanding < 0:
        raise ValidationError("rectified cannot exceed reported")
    required_rate = outstanding / months_remaining if months_remaining else float(outstanding)
    if outstanding == 0:
        state = "defects_cleared"
    elif months_remaining <= 1.0:
        state = "defects_outstanding_period_ending"
    elif required_rate > 20.0:
        state = "rectification_rate_unachievable"
    else:
        state = "rectification_on_track"
    return {
        "state": state,
        "defects_outstanding": outstanding,
        "required_rectifications_per_month": round(required_rate, 4),
    }
