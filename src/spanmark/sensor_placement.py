"""Sensor placement: covering elements with fewest sensors.

Structural health monitoring budgets buy limited
sensors. Greedy set cover states which positions
watch the most critical elements first.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


@dataclass(frozen=True)
class SensorSite:
    """A candidate sensor position and what it observes."""

    code: str
    observes: frozenset[str]
    install_cost: float

    def __post_init__(self) -> None:
        if not self.code.strip() or not self.observes:
            raise ValidationError("site needs a code and observed elements")
        require_positive_fields(install_cost=self.install_cost)


def greedy_coverage(
    *,
    sites: list[SensorSite],
    required_elements: set[str],
    max_sensors: int,
) -> dict[str, Any]:
    """Greedily cover required elements by gain per cost.

    Each pick maximises newly covered elements per
    install cost until coverage completes or the
    sensor budget runs out.
    """
    if max_sensors < 1 or not required_elements:
        raise ValidationError("sensor budget and required elements needed")
    uncovered = set(required_elements)
    picked: list[str] = []
    total_cost = 0.0
    remaining = list(sites)
    while uncovered and len(picked) < max_sensors and remaining:

        def score(site: SensorSite, pending: set[str] = uncovered) -> float:
            return len(site.observes & pending) / site.install_cost

        best_site = max(remaining, key=score)
        if score(best_site) <= 0.0:
            break
        picked.append(best_site.code)
        total_cost += best_site.install_cost
        uncovered -= best_site.observes
        remaining.remove(best_site)
    coverage_share = 1.0 - len(uncovered) / len(required_elements)
    if not uncovered:
        state = "full_coverage_achieved"
    elif coverage_share >= 0.8:
        state = "coverage_mostly_complete"
    else:
        state = "coverage_incomplete"
    return {
        "state": state,
        "picked_sites": picked,
        "total_install_cost": round(total_cost, 4),
        "coverage_share": round(coverage_share, 4),
        "uncovered_elements": sorted(uncovered),
    }
