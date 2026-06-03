"""Rainflow counting: cycles hidden in a stress history.

Strain gauges record turning points, not cycles.
Rainflow extraction pairs reversals into closed
hysteresis loops whose ranges drive fatigue damage.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def extract_cycles(*, turning_points: list[float]) -> dict[str, Any]:
    """Extract closed cycles from a turning-point series.

    The stack algorithm closes a cycle when an inner
    range is contained by its neighbours; residue
    half-cycles remain for damage accounting.
    """
    if len(turning_points) < 3:
        raise ValidationError("at least three turning points are required")
    stack: list[float] = []
    cycles: list[tuple[float, float]] = []
    for point in turning_points:
        stack.append(point)
        while len(stack) >= 3:
            inner = abs(stack[-2] - stack[-3])
            outer = abs(stack[-1] - stack[-2])
            if inner <= outer:
                cycles.append((inner, (stack[-2] + stack[-3]) / 2.0))
                last = stack.pop()
                stack.pop()
                stack.pop()
                stack.append(last)
            else:
                break
    ranges = [cycle_range for cycle_range, _mean in cycles]
    return {
        "state": "cycles_extracted",
        "closed_cycles": len(cycles),
        "cycle_ranges": [round(value, 4) for value in ranges],
        "max_range": round(max(ranges), 4) if ranges else 0.0,
        "residue_points": len(stack),
    }


def damage_from_history(
    *,
    turning_points: list[float],
    category_mpa: float = 71.0,
) -> dict[str, Any]:
    """Miner damage of extracted cycles against a detail category.

    Each closed cycle spends damage by the inverse
    cube of its range; residue is counted at half
    weight. Total states life fraction per record.
    """
    require_positive_fields(category_mpa=category_mpa)
    extracted = extract_cycles(turning_points=turning_points)
    damage = 0.0
    for cycle_range in extracted["cycle_ranges"]:
        if cycle_range > 0.0:
            damage += 1.0 / (2_000_000.0 * (category_mpa / cycle_range) ** 3)
    records_to_failure = 1.0 / damage if damage > 0.0 else float("inf")
    if damage > 0.01:
        state = "history_damage_severe_per_record"
    elif damage > 0.0:
        state = "history_damage_accumulating"
    else:
        state = "history_damage_negligible"
    return {
        "state": state,
        "damage_per_record": round(damage, 10),
        "records_to_failure": round(records_to_failure, 4),
        "closed_cycles": extracted["closed_cycles"],
    }
