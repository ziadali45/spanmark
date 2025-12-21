"""Pile group efficiency and load distribution.

Piles in a group carry less each than a single pile alone,
and overturning moment loads corner piles hardest. Screening
estimates group efficiency from spacing and the extreme
pile load under vertical load plus moment.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_nonnegative,
    require_positive,
    require_share,
    state_result,
)

# Spacing below this many diameters wastes pile capacity
# through overlapping stress bulbs.
SPACING_MIN_DIAMETERS = 3.0


def group_efficiency(*, rows: float, columns: float, spacing_diameters: float) -> float:
    """Converse-Labarre group efficiency estimate."""
    checked_rows = require_positive(rows, "rows", max_value=50.0)
    checked_columns = require_positive(columns, "columns", max_value=50.0)
    spacing = require_positive(spacing_diameters, "spacing_diameters", max_value=20.0)
    theta = math.degrees(math.atan(1.0 / spacing))
    loss = theta * ((checked_rows - 1.0) * checked_columns + (checked_columns - 1.0) * checked_rows)
    return round(max(1.0 - loss / (90.0 * checked_rows * checked_columns), 0.0), 4)


def pile_group_assessment(
    *,
    pile_count: float,
    rows: float,
    columns: float,
    spacing_diameters: float,
    vertical_load_kn: float,
    moment_knm: float,
    group_width_m: float,
    single_capacity_kn: float,
) -> dict[str, Any]:
    """Judge group capacity and extreme pile load."""
    count = require_positive(pile_count, "pile_count", max_value=2_500.0)
    efficiency = group_efficiency(rows=rows, columns=columns, spacing_diameters=spacing_diameters)
    load = require_positive(vertical_load_kn, "vertical_load_kn", max_value=10_000_000.0)
    moment = require_nonnegative(moment_knm, "moment_knm", max_value=10_000_000.0)
    width = require_positive(group_width_m, "group_width_m", max_value=200.0)
    capacity = require_positive(single_capacity_kn, "single_capacity_kn", max_value=100_000.0)
    group_capacity = round(count * capacity * efficiency, 3)
    extreme = round(load / count + moment * (width / 2.0) / (count * (width / 2.0) ** 2 / 2.0), 3)
    state = first_failure_state(
        (load > group_capacity, "group_overloaded"),
        (extreme > capacity, "corner_pile_overloaded"),
        (spacing_diameters < SPACING_MIN_DIAMETERS, "piles_too_close"),
        (efficiency < 0.7, "efficiency_low"),
    )
    return state_result(
        state,
        group_efficiency=efficiency,
        group_capacity_kn=group_capacity,
        extreme_pile_kn=extreme,
    )


def group_settlement(
    *,
    group_width_m: float,
    pile_diameter_m: float,
    single_pile_settlement_mm: float,
    allowable_settlement_mm: float,
    differential_share: float,
) -> dict[str, Any]:
    """Group settlement scaled from the single-pile test.

    A load test proves one pile; the group settles more
    because stress bulbs overlap and the loaded zone
    reaches deeper, weaker ground. Scaling single-pile
    settlement by the square root of group width over
    pile diameter states that penalty, and the
    differential share states what the structure feels.
    """
    width = require_positive(group_width_m, "group_width_m", max_value=200.0)
    diameter = require_positive(pile_diameter_m, "pile_diameter_m", max_value=10.0)
    single = require_positive(
        single_pile_settlement_mm, "single_pile_settlement_mm", max_value=1_000.0
    )
    allowable = require_positive(
        allowable_settlement_mm, "allowable_settlement_mm", max_value=1_000.0
    )
    differential = require_share(differential_share, "differential_share")
    ratio = math.sqrt(width / diameter)
    group_mm = single * ratio
    differential_mm = group_mm * differential
    state = first_failure_state(
        (group_mm > allowable, "group_settlement_beyond_allowable"),
        (differential_mm > 0.5 * allowable, "differential_settlement_governs"),
        (group_mm > 0.85 * allowable, "group_settlement_margin_thin"),
        ok_state="group_settlement_workable",
    )
    return state_result(
        state,
        settlement_ratio=round(ratio, 4),
        group_settlement_mm=round(group_mm, 3),
        differential_settlement_mm=round(differential_mm, 3),
        utilisation=round(group_mm / allowable, 4),
    )
