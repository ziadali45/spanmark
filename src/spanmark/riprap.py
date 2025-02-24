"""Riprap armour against pier scour.

Stone dumped around a pier only works if the flow cannot
move it: undersized rock becomes bedload, and a layer one
stone thick opens windows to the soil beneath. Screening
required stone size, layer thickness, and filter
compatibility names whether the armour is a system or a
pile of rocks waiting for the next flood.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_finite_range,
    require_positive,
)

# Layer thinner than this many stone diameters leaves
# gaps no placement accuracy on a barge can close.
LAYER_DIAMETERS_LIMIT = 1.5
# Filter ratio ceiling: coarser armour over finer filter
# lets the filter migrate up through the voids.
FILTER_RATIO_LIMIT = 5.0


def required_stone_mm(
    *, velocity_m_s: float, stone_density_kg_m3: float, water_density_kg_m3: float
) -> float:
    """Isbash stone size stable against the stated velocity.

    Critical velocity grows with the square root of stone
    diameter and submerged density; inverting it sizes the
    stone the design flood cannot roll away.
    """
    velocity = require_positive(velocity_m_s, "velocity_m_s", max_value=20.0)
    stone = require_positive(stone_density_kg_m3, "stone_density_kg_m3", max_value=5_000.0)
    water = require_positive(water_density_kg_m3, "water_density_kg_m3", max_value=2_000.0)
    specific = stone / water - 1.0
    diameter_m = velocity**2 / (2.0 * GRAVITY_M_S2 * specific * 0.86**2)
    return round(diameter_m * 1_000.0, 2)


def riprap_assessment(
    *,
    velocity_m_s: float,
    stone_density_kg_m3: float,
    water_density_kg_m3: float,
    placed_stone_mm: float,
    layer_thickness_mm: float,
    filter_stone_mm: float,
    apron_width_m: float,
    scour_depth_m: float,
) -> dict[str, Any]:
    """Screen placed riprap against flow, layer, and filter.

    Apron width must cover the scour hole slope the stone
    will launch into; a narrow apron armours the pier
    face and abandons the hole edge.
    """
    placed = require_positive(placed_stone_mm, "placed_stone_mm", max_value=5_000.0)
    layer = require_positive(layer_thickness_mm, "layer_thickness_mm", max_value=5_000.0)
    filter_stone = require_positive(filter_stone_mm, "filter_stone_mm", max_value=5_000.0)
    apron = require_positive(apron_width_m, "apron_width_m", max_value=200.0)
    scour = require_positive(scour_depth_m, "scour_depth_m", max_value=50.0)
    required = required_stone_mm(
        velocity_m_s=velocity_m_s,
        stone_density_kg_m3=stone_density_kg_m3,
        water_density_kg_m3=water_density_kg_m3,
    )
    state = first_failure_state(
        (placed < required, "stone_undersized"),
        (layer / placed < LAYER_DIAMETERS_LIMIT, "layer_too_thin"),
        (placed / filter_stone > FILTER_RATIO_LIMIT, "filter_incompatible"),
        (apron < 2.0 * scour, "apron_too_narrow"),
        ok_state="acceptable",
    )
    return {
        "required_stone_mm": required,
        "layer_diameters": round(layer / placed, 3),
        "filter_ratio": round(placed / filter_stone, 3),
        "state": state,
    }


def grouted_assessment(
    *,
    grout_coverage_share: float,
    panel_area_m2: float,
    uplift_pressure_kpa: float,
    panel_weight_kpa: float,
    joint_spacing_m: float,
    drainage_share: float,
) -> dict[str, Any]:
    """Screen grouted riprap panels against uplift.

    Grout locks stone into a slab that flood pressure
    can lift whole; drainage relieves it, joints let
    panels articulate, and partial grout is worse than
    none because it traps pressure under a rigid skin.
    """
    coverage = require_finite_range(grout_coverage_share, "grout_coverage_share", 0.0, 1.0)
    area = require_positive(panel_area_m2, "panel_area_m2", max_value=100_000.0)
    uplift = require_positive(uplift_pressure_kpa, "uplift_pressure_kpa", max_value=1_000.0)
    weight = require_positive(panel_weight_kpa, "panel_weight_kpa", max_value=1_000.0)
    spacing = require_positive(joint_spacing_m, "joint_spacing_m", max_value=100.0)
    drainage = require_finite_range(drainage_share, "drainage_share", 0.0, 1.0)
    net = uplift * (1.0 - drainage)
    state = first_failure_state(
        (0.2 < coverage < 0.8, "partial_grout_traps_pressure"),
        (net > weight, "panel_uplift_expected"),
        (spacing > 10.0, "joint_spacing_excessive"),
        (area > 500.0 and drainage < 0.5, "large_panel_undrained"),
        ok_state="acceptable",
    )
    return {"net_uplift_kpa": round(net, 4), "state": state}
