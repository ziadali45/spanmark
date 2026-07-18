"""Continuous improvement: lessons and defect recurrence.

Repeat defects signal systemic causes. Recurrence
rate and lesson implementation state learning.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def defect_recurrence(
    *,
    total_defects: int,
    repeat_defects: int,
    bridges_inspected: int,
) -> dict[str, Any]:
    """Repeat defect rate across inspected bridges.

    High recurrence means repairs treat symptoms;
    rate states systemic improvement need.
    """
    require_nonnegative_fields(
        total_defects=float(total_defects),
        repeat_defects=float(repeat_defects),
    )
    require_positive_fields(bridges_inspected=float(bridges_inspected))
    if repeat_defects > total_defects:
        raise ValidationError("repeat defects cannot exceed total")
    recurrence_share = repeat_defects / total_defects if total_defects else 0.0
    defects_per_bridge = total_defects / bridges_inspected
    if recurrence_share > 0.3:
        state = "recurrence_high_systemic_causes"
    elif recurrence_share > 0.15:
        state = "recurrence_moderate"
    else:
        state = "recurrence_low_repairs_effective"
    return {
        "state": state,
        "recurrence_share": round(recurrence_share, 4),
        "defects_per_bridge": round(defects_per_bridge, 4),
    }


def lesson_implementation(
    *,
    lessons_identified: int,
    lessons_implemented: int,
    months_since_review: float,
) -> dict[str, Any]:
    """Lesson implementation rate after reviews.

    Identified lessons unimplemented repeat failures;
    rate and age state learning discipline.
    """
    require_nonnegative_fields(
        lessons_identified=float(lessons_identified),
        lessons_implemented=float(lessons_implemented),
        months_since_review=months_since_review,
    )
    if lessons_implemented > lessons_identified:
        raise ValidationError("implemented cannot exceed identified")
    rate = lessons_implemented / lessons_identified if lessons_identified else 1.0
    if rate >= 0.9:
        state = "lessons_embedded"
    elif rate >= 0.6:
        state = "lessons_partially_implemented"
    else:
        state = "lessons_not_learned_escalate"
    return {
        "state": state,
        "implementation_rate": round(rate, 4),
        "lessons_outstanding": lessons_identified - lessons_implemented,
    }
