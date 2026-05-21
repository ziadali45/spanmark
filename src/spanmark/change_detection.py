"""Change detection: shifts hiding in monitoring series.

Bearing movement, tilt, and strain series drift
before they jump. CUSUM accumulation states when a
series has shifted beyond noise.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def cusum_shift(
    *,
    readings: list[float],
    baseline_mean: float,
    allowance: float,
    decision_interval: float,
) -> dict[str, Any]:
    """Two-sided CUSUM shift detection against a baseline.

    Deviations beyond the allowance accumulate; when
    either sum crosses the decision interval the
    series has shifted, and the crossing index dates
    the change.
    """
    require_positive_fields(allowance=allowance, decision_interval=decision_interval)
    if len(readings) < 2:
        raise ValidationError("at least two readings are required")
    upper = 0.0
    lower = 0.0
    crossing_index: int | None = None
    direction: str | None = None
    for index, reading in enumerate(readings):
        upper = max(0.0, upper + reading - baseline_mean - allowance)
        lower = max(0.0, lower + baseline_mean - allowance - reading)
        if upper >= decision_interval:
            crossing_index = index
            direction = "upward"
            break
        if lower >= decision_interval:
            crossing_index = index
            direction = "downward"
            break
    state = "no_shift_detected" if crossing_index is None else f"shift_detected_{direction}"
    return {
        "state": state,
        "crossing_index": crossing_index,
        "upper_sum": round(upper, 4),
        "lower_sum": round(lower, 4),
    }
