"""Shared arithmetic over sets of field readings.

Several registers judge a survey by the same summary: how many
readings, their mean, their extremes, and their spread. That
summary lives here once so a coating film survey and a lux
grid cannot drift into two definitions of the same numbers.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_finite_range


def validated_readings(
    readings: list[float], field: str, *, low: float, high: float
) -> list[float]:
    """A non-empty reading set with every value in range."""
    if not readings:
        raise ValidationError(f"{field} must name at least one reading")
    return [require_finite_range(reading, field, low, high) for reading in readings]


def reading_summary(readings: list[float]) -> dict[str, Any]:
    """Count, mean, extremes, and spread of a validated set."""
    mean = sum(readings) / len(readings)
    variance = sum((reading - mean) ** 2 for reading in readings) / len(readings)
    return {
        "readings": len(readings),
        "mean": round(mean, 2),
        "minimum": round(min(readings), 2),
        "maximum": round(max(readings), 2),
        "std_dev": round(math.sqrt(variance), 2),
    }
