"""Risk simulation: cost outcomes under uncertainty.

Intervention costs and deterioration rates vary.
Seeded Monte Carlo states percentile outcomes
reproducibly, so a budget argument can be rerun
and audited.
"""

from __future__ import annotations

import random
import statistics
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def simulate_cost_percentiles(
    *,
    base_cost: float,
    cost_variation_share: float,
    trials: int = 2000,
    seed: int = 42,
) -> dict[str, Any]:
    """Percentile costs from lognormal variation around base.

    The seeded generator makes percentiles stable
    between runs; P80 states the budget that covers
    four outcomes in five.
    """
    require_positive_fields(base_cost=base_cost, cost_variation_share=cost_variation_share)
    if trials < 100:
        raise ValidationError("at least one hundred trials are required")
    generator = random.Random(seed)
    outcomes = sorted(
        base_cost * generator.lognormvariate(0.0, cost_variation_share) for _ in range(trials)
    )

    def percentile(share: float) -> float:
        index = min(trials - 1, int(share * trials))
        return outcomes[index]

    p50 = percentile(0.5)
    p80 = percentile(0.8)
    contingency_share = p80 / base_cost - 1.0
    if contingency_share > 0.4:
        state = "cost_uncertainty_high"
    elif contingency_share > 0.2:
        state = "cost_uncertainty_material"
    else:
        state = "cost_uncertainty_modest"
    return {
        "state": state,
        "p50_cost": round(p50, 4),
        "p80_cost": round(p80, 4),
        "mean_cost": round(statistics.fmean(outcomes), 4),
        "contingency_share_for_p80": round(contingency_share, 4),
        "trials": trials,
    }
