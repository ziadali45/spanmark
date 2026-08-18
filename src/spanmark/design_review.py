"""Design review: independent check categories.

Bridge designs receive independent checks by
category. Check effort and comment closure state
assurance before construction.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def check_category(
    *,
    span_m: float,
    novel_structure: bool,
    difficult_ground: bool,
) -> dict[str, Any]:
    """Independent check category for a bridge design.

    Long spans, novel forms, and difficult ground
    raise the check category and the independence
    required of the checker.
    """
    require_positive_fields(span_m=span_m)
    score = 0
    if span_m > 100.0:
        score += 2
    elif span_m > 40.0:
        score += 1
    if novel_structure:
        score += 2
    if difficult_ground:
        score += 1
    if score >= 4:
        category = 3
    elif score >= 2:
        category = 2
    elif score >= 1:
        category = 1
    else:
        category = 0
    return {
        "state": "check_category_assigned",
        "check_category": category,
        "complexity_score": score,
    }


def comment_closure(
    *,
    comments_raised: int,
    comments_closed: int,
    critical_open: int = 0,
) -> dict[str, Any]:
    """Design check comment closure status.

    Open critical comments block construction
    approval however high the overall closure rate.
    """
    require_nonnegative_fields(
        comments_raised=float(comments_raised),
        comments_closed=float(comments_closed),
        critical_open=float(critical_open),
    )
    if comments_closed > comments_raised:
        raise ValidationError("closed comments cannot exceed raised")
    closure_rate = comments_closed / comments_raised if comments_raised else 1.0
    if critical_open > 0:
        state = "critical_comments_open_approval_blocked"
    elif closure_rate < 0.9:
        state = "comment_closure_incomplete"
    else:
        state = "comments_closed_approval_ready"
    return {
        "state": state,
        "closure_rate": round(closure_rate, 4),
        "comments_open": comments_raised - comments_closed,
    }
