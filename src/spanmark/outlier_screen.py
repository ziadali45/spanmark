"""Outlier screening: bad readings before bad decisions.

Sensor spikes and transcription errors poison
condition statistics. Median absolute deviation
screening flags outliers robustly where mean and
deviation would be dragged by the outliers.
"""

from __future__ import annotations

import statistics
from typing import Any

from spanmark.errors import ValidationError


def mad_outliers(
    *,
    readings: list[float],
    threshold: float = 3.5,
) -> dict[str, Any]:
    """Flag readings by modified z-score from median and MAD.

    The median resists the outliers it hunts; scores
    beyond threshold mark readings to quarantine
    before they enter condition averages.
    """
    if len(readings) < 4 or threshold <= 0.0:
        raise ValidationError("at least four readings, positive threshold")
    median = statistics.median(readings)
    deviations = [abs(reading - median) for reading in readings]
    mad = statistics.median(deviations)
    flagged: list[int] = []
    if mad > 0.0:
        for index, reading in enumerate(readings):
            score = 0.6745 * (reading - median) / mad
            if abs(score) > threshold:
                flagged.append(index)
    share = len(flagged) / len(readings)
    if share > 0.2:
        state = "readings_heavily_contaminated"
    elif flagged:
        state = "outliers_quarantined"
    else:
        state = "readings_clean"
    return {
        "state": state,
        "median": round(median, 4),
        "mad": round(mad, 4),
        "outlier_indices": flagged,
        "outlier_share": round(share, 4),
    }
