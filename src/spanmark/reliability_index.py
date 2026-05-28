"""Reliability index: safety margin in standard deviations.

Load and resistance both scatter. The reliability
index states failure probability on a scale where
each unit is an order of magnitude of safety.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive_fields


def beta_index(
    *,
    mean_resistance: float,
    resistance_deviation: float,
    mean_load_effect: float,
    load_deviation: float,
) -> dict[str, Any]:
    """Reliability index from mean and scatter of R and S.

    Margin divided by combined scatter gives beta;
    normal tail probability follows. Target beta
    separates new design from assessment of the old.
    """
    require_positive_fields(
        mean_resistance=mean_resistance,
        resistance_deviation=resistance_deviation,
        mean_load_effect=mean_load_effect,
        load_deviation=load_deviation,
    )
    margin = mean_resistance - mean_load_effect
    combined = math.hypot(resistance_deviation, load_deviation)
    beta = margin / combined
    failure_probability = 0.5 * math.erfc(beta / math.sqrt(2.0))
    if beta >= 3.8:
        state = "reliability_new_design_level"
    elif beta >= 3.0:
        state = "reliability_assessment_level"
    elif beta >= 2.0:
        state = "reliability_below_target"
    else:
        state = "reliability_inadequate"
    return {
        "state": state,
        "beta_index": round(beta, 4),
        "failure_probability": failure_probability,
        "mean_margin": round(margin, 4),
    }
