"""Riprap launch aprons at pier scour countermeasures.

A launch apron stores extra stone at the edge of the
protected bed so that when scour deepens, rock launches
down the slope and armours it instead of leaving the
pier exposed. Screening apron volume against scour
depth and slope names whether enough stone is waiting
for the flood that needs it.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Launched slope the stone must cover, horizontal to
# vertical, for stable riprap under flow.
LAUNCH_SLOPE = 2.0


def required_apron_volume_m3_per_m(*, scour_depth_m: float, stone_thickness_m: float) -> float:
    """Stone volume to armour the launched slope per metre.

    The apron must supply a full thickness layer over
    the slope the scour hole will cut; volume short of
    that launches thin and unravels from the toe.
    """
    depth = require_positive(scour_depth_m, "scour_depth_m", max_value=30.0)
    thickness = require_positive(stone_thickness_m, "stone_thickness_m", max_value=5.0)
    slope_length = depth * math.sqrt(1.0 + LAUNCH_SLOPE**2)
    return round(slope_length * thickness, 4)


def apron_assessment(
    *,
    scour_depth_m: float,
    stone_thickness_m: float,
    apron_volume_m3_per_m: float,
    apron_width_m: float,
    stone_size_mm: float,
    required_stone_mm: float,
) -> dict[str, Any]:
    """Screen apron volume, width, and stone size."""
    provided = require_positive(apron_volume_m3_per_m, "apron_volume_m3_per_m", max_value=1_000.0)
    width = require_positive(apron_width_m, "apron_width_m", max_value=100.0)
    stone = require_positive(stone_size_mm, "stone_size_mm", max_value=5_000.0)
    required_stone = require_positive(required_stone_mm, "required_stone_mm", max_value=5_000.0)
    required = required_apron_volume_m3_per_m(
        scour_depth_m=scour_depth_m, stone_thickness_m=stone_thickness_m
    )
    state = first_failure_state(
        (provided < required, "apron_volume_insufficient"),
        (stone < required_stone, "stone_size_insufficient"),
        (width < scour_depth_m * LAUNCH_SLOPE, "apron_width_insufficient"),
    )
    return state_result(state, required_volume_m3_per_m=required)


def filter_layer_assessment(
    *,
    stone_d15_mm: float,
    filter_d85_mm: float,
    base_d85_mm: float,
    filter_thickness_mm: float,
    stone_size_mm: float,
) -> dict[str, Any]:
    """Screen the granular filter beneath launched stone.

    Without a filter, flow winnows bed material up
    through the riprap voids and the apron sinks into
    its own scour hole; the filter must retain the base
    while draining faster than the base delivers water.
    """
    stone = require_positive(stone_d15_mm, "stone_d15_mm", max_value=5_000.0)
    filter_d85 = require_positive(filter_d85_mm, "filter_d85_mm", max_value=5_000.0)
    base = require_positive(base_d85_mm, "base_d85_mm", max_value=5_000.0)
    thickness = require_positive(filter_thickness_mm, "filter_thickness_mm", max_value=5_000.0)
    size = require_positive(stone_size_mm, "stone_size_mm", max_value=5_000.0)
    retention = filter_d85 / base
    permeability = stone / filter_d85
    state = first_failure_state(
        (retention > 5.0, "filter_retention_failed"),
        (permeability < 4.0, "filter_permeability_low"),
        (thickness < size, "filter_thickness_insufficient"),
    )
    return state_result(
        state,
        retention_ratio=round(retention, 4),
        permeability_ratio=round(permeability, 4),
    )


def launched_thickness(
    *,
    apron_volume_m3_per_m: float,
    observed_scour_depth_m: float,
    design_scour_depth_m: float,
    minimum_thickness_m: float,
    stone_loss_share: float,
) -> dict[str, Any]:
    """Stone thickness remaining after the apron has launched.

    Design volume is a promise; launched thickness is the
    fact. Stone lost to the current, buried, or spread
    thinner than the slope demands leaves the toe bare,
    and scour already deeper than design means the apron
    was sized for a smaller flood than the river sent.
    """
    volume = require_positive(apron_volume_m3_per_m, "apron_volume_m3_per_m", max_value=1_000.0)
    observed = require_positive(observed_scour_depth_m, "observed_scour_depth_m", max_value=30.0)
    design = require_positive(design_scour_depth_m, "design_scour_depth_m", max_value=30.0)
    minimum = require_positive(minimum_thickness_m, "minimum_thickness_m", max_value=5.0)
    loss = require_finite_range(stone_loss_share, "stone_loss_share", 0.0, 1.0)
    slope_length = observed * math.sqrt(1.0 + LAUNCH_SLOPE**2)
    remaining_volume = volume * (1.0 - loss)
    thickness = remaining_volume / slope_length
    state = first_failure_state(
        (thickness < minimum, "launched_stone_too_thin_toe_bare"),
        (observed > design, "scour_deeper_than_design_apron_undersized"),
        (loss >= 0.3, "third_of_stone_lost_replenish"),
        (thickness < 1.2 * minimum, "launched_thickness_margin_thin"),
        ok_state="launched_apron_holding",
    )
    return state_result(
        state,
        launched_thickness_m=round(thickness, 4),
        slope_length_m=round(slope_length, 4),
        remaining_volume_m3_per_m=round(remaining_volume, 4),
        scour_to_design_ratio=round(observed / design, 4),
    )
