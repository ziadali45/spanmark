"""Bayesian updating: inspection evidence revises belief.

NDT indications are imperfect witnesses. Bayes
combines prior defect probability with detection
and false-call rates to state posterior belief
after each inspection result.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError


def posterior_defect_probability(
    *,
    prior_probability: float,
    detection_probability: float,
    false_call_probability: float,
    indication_found: bool,
) -> dict[str, Any]:
    """Posterior defect probability after one inspection result.

    A found indication raises belief by detection
    strength against false calls; a clean result
    lowers it by the miss rate. Neither reaches
    certainty, which is the point.
    """
    for name, value in (
        ("prior", prior_probability),
        ("detection", detection_probability),
        ("false_call", false_call_probability),
    ):
        if not 0.0 < value < 1.0:
            raise ValidationError(f"{name} probability must be in (0, 1)")
    if indication_found:
        numerator = detection_probability * prior_probability
        denominator = numerator + false_call_probability * (1.0 - prior_probability)
    else:
        numerator = (1.0 - detection_probability) * prior_probability
        denominator = numerator + (1.0 - false_call_probability) * (1.0 - prior_probability)
    posterior = numerator / denominator
    if posterior > 0.8:
        state = "defect_probable_act"
    elif posterior > 0.3:
        state = "defect_possible_monitor"
    else:
        state = "defect_unlikely"
    return {
        "state": state,
        "prior_probability": prior_probability,
        "posterior_probability": round(posterior, 6),
        "indication_found": indication_found,
    }
