"""Expected loss: hazard, fragility, and consequence combined.

Annual expected loss integrates damage probability
over hazard frequency. Portfolio ranking by
expected loss states where mitigation money works
hardest.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.fragility_curve import damage_probability


def annual_expected_loss(
    *,
    hazard_scenarios: list[tuple[float, float]],
    median_intensity: float,
    replacement_cost: float,
    dispersion: float = 0.5,
) -> dict[str, Any]:
    """Expected annual loss over discrete hazard scenarios.

    Each scenario pairs intensity with annual
    frequency; fragility converts to damage chance
    and replacement cost to money.
    """
    if not hazard_scenarios or replacement_cost <= 0.0:
        raise ValidationError("scenarios and positive cost required")
    expected = 0.0
    contributions: list[float] = []
    for intensity, frequency in hazard_scenarios:
        if frequency < 0.0:
            raise ValidationError("frequencies must not be negative")
        probability = damage_probability(
            intensity=intensity,
            median_intensity=median_intensity,
            dispersion=dispersion,
        )["damage_probability"]
        contribution = frequency * probability * replacement_cost
        contributions.append(round(contribution, 4))
        expected += contribution
    loss_ratio = expected / replacement_cost
    if loss_ratio > 0.01:
        state = "expected_loss_high_mitigate"
    elif loss_ratio > 0.001:
        state = "expected_loss_material"
    else:
        state = "expected_loss_low"
    return {
        "state": state,
        "annual_expected_loss": round(expected, 4),
        "loss_ratio_per_year": round(loss_ratio, 6),
        "scenario_contributions": contributions,
    }
