"""Shared arithmetic over sets of field readings.

Several registers judge a survey by the same summary: how many
readings, their mean, their extremes, and their spread. That
summary lives here once so a coating film survey and a lux
grid cannot drift into two definitions of the same numbers.
"""

from __future__ import annotations

import statistics
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    state_result,
)


def validated_readings(
    readings: list[float], field: str, *, low: float, high: float
) -> list[float]:
    """A non-empty reading set with every value in range."""
    require_count(len(readings), field, max_count=100_000)
    return [require_finite_range(reading, field, low, high) for reading in readings]


def reading_summary(readings: list[float]) -> dict[str, Any]:
    """Count, mean, extremes, and spread of a validated set.

    The verdict names the spread relative to the mean:
    a set whose standard deviation rivals its mean is
    not one population measured noisily but two
    conditions averaged together, and quoting its mean
    as the survey result misleads whoever acts on it.
    """
    mean = statistics.fmean(readings)
    spread = statistics.pstdev(readings)
    verdict = first_failure_state(
        (mean != 0 and spread >= abs(mean), "spread_rivals_mean_two_conditions"),
        (mean != 0 and spread >= abs(mean) * 0.5, "spread_wide_check_extremes"),
        ok_state="readings_consistent",
    )
    return state_result(
        verdict,
        readings=len(readings),
        mean=round(mean, 2),
        minimum=round(min(readings), 2),
        maximum=round(max(readings), 2),
        std_dev=round(spread, 2),
    )
