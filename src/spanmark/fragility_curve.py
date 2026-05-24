"""Fragility curves: damage probability against intensity.

Earthquake, flood, and scour intensity map to
damage-state probability through lognormal curves.
Median intensity and dispersion state portfolio
risk at any hazard level.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive_fields


def damage_probability(
    *,
    intensity: float,
    median_intensity: float,
    dispersion: float = 0.5,
) -> dict[str, Any]:
    """Lognormal fragility probability at an intensity.

    At median intensity damage is a coin toss;
    dispersion spreads the transition. The curve
    feeds expected loss across a bridge stock.
    """
    require_positive_fields(
        intensity=intensity,
        median_intensity=median_intensity,
        dispersion=dispersion,
    )
    z_score = math.log(intensity / median_intensity) / dispersion
    probability = 0.5 * math.erfc(-z_score / math.sqrt(2.0))
    if probability > 0.8:
        state = "damage_almost_certain"
    elif probability > 0.5:
        state = "damage_more_likely_than_not"
    elif probability > 0.2:
        state = "damage_possible"
    else:
        state = "damage_unlikely"
    return {
        "state": state,
        "damage_probability": round(probability, 6),
        "intensity_ratio": round(intensity / median_intensity, 4),
    }
