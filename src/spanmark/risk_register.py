"""Risk register analytics: exposure and contingency.

Project risk registers price uncertainty into
contingency. Expected value, correlation, and
percentile states budget confidence.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def expected_exposure(
    *,
    risks: list[tuple[float, float]],
) -> dict[str, Any]:
    """Expected cost exposure from probability-impact pairs.

    Sum of probability times impact states mean
    contingency; largest single risk states
    concentration.
    """
    if not risks:
        raise ValidationError("at least one risk is required")
    exposures = []
    for probability, impact in risks:
        if not 0.0 <= probability <= 1.0:
            raise ValidationError("probability must be in [0, 1]")
        require_nonnegative_fields(impact=impact)
        exposures.append(probability * impact)
    total = sum(exposures)
    largest_share = max(exposures) / total if total else 0.0
    if largest_share > 0.5:
        state = "exposure_concentrated_single_risk"
    elif largest_share > 0.3:
        state = "exposure_moderately_concentrated"
    else:
        state = "exposure_diversified"
    return {
        "state": state,
        "expected_exposure": round(total, 4),
        "largest_risk_share": round(largest_share, 4),
        "risk_count": len(risks),
    }


def contingency_percentile(
    *,
    mean_exposure: float,
    standard_deviation: float,
    percentile: float = 80.0,
) -> dict[str, Any]:
    """Contingency at a confidence percentile.

    Normal approximation over register exposure;
    P80 contingency states budget confidence level.
    """
    require_nonnegative_fields(mean_exposure=mean_exposure, standard_deviation=standard_deviation)
    require_positive_fields(percentile=percentile)
    z_values = {50.0: 0.0, 80.0: 0.84, 90.0: 1.28, 95.0: 1.64}
    if percentile not in z_values:
        raise ValidationError(f"unsupported percentile {percentile}")
    contingency = mean_exposure + z_values[percentile] * standard_deviation
    return {
        "state": "contingency_sized",
        "percentile": percentile,
        "contingency": round(contingency, 4),
        "coefficient_of_variation": round(
            standard_deviation / mean_exposure if mean_exposure else math.inf, 4
        ),
    }
