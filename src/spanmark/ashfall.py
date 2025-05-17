"""Volcanic ashfall on a crossing: load, grip, and removal.

Dry ash is a nuisance; wet ash is a load case. Rain turns
a centimetre of fall into a dense slurry that adds dead
load to a deck never checked for it, turns surfacing to
grease, and sets hard in drainage if it is left to dry
again. The screen states wet load against spare deck
capacity, the volume to cart away, and whether traffic
keeps grip while removal is organised.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Dry ash bulk density, kilograms per cubic metre;
# wetting roughly doubles it as pores fill with water.
DRY_DENSITY_KG_M3 = 800.0
WET_DENSITY_KG_M3 = 1_600.0
# Ash depth at which wet grip on surfacing is lost for
# ordinary tyres, millimetres.
GRIP_LOSS_MM = 10.0
# Share of spare deck capacity the ash load may take
# before the crossing is restricted to light traffic.
LOAD_SHARE_LIMIT = 0.5


def ash_load_kpa(*, depth_mm: float, wet_share: float) -> float:
    """Uniform load of an ash layer on the deck, kPa.

    Depth times density is mass per square metre; density
    slides from dry to wet with the share of the layer
    rain has soaked, because ash rarely wets evenly.
    """
    depth = require_finite_range(depth_mm, "depth_mm", 0.0, 1_000.0)
    share = require_finite_range(wet_share, "wet_share", 0.0, 1.0)
    density = DRY_DENSITY_KG_M3 + share * (WET_DENSITY_KG_M3 - DRY_DENSITY_KG_M3)
    return round(depth / 1_000.0 * density * GRAVITY_M_S2 / 1_000.0, 4)


def removal_volume_m3(*, depth_mm: float, deck_area_m2: float, bulking: float = 1.3) -> float:
    """Loose volume to cart away after scraping, m3.

    Scraped ash bulks up in the truck; planning removal
    on in-place volume understates the fleet by the
    bulking share and strands the last loads on deck.
    """
    depth = require_finite_range(depth_mm, "depth_mm", 0.0, 1_000.0)
    area = require_positive(deck_area_m2, "deck_area_m2", max_value=1_000_000.0)
    factor = require_finite_range(bulking, "bulking", 1.0, 2.0)
    return round(depth / 1_000.0 * area * factor, 2)


def ashfall_assessment(
    *,
    depth_mm: float,
    wet_share: float,
    spare_capacity_kpa: float,
    deck_area_m2: float,
) -> dict[str, Any]:
    """Screen one ashfall for load, grip, and cleanup.

    Load against spare capacity decides restriction;
    grip decides the traffic warning even when the
    structure is comfortably strong enough.
    """
    load = ash_load_kpa(depth_mm=depth_mm, wet_share=wet_share)
    spare = require_positive(spare_capacity_kpa, "spare_capacity_kpa", max_value=100.0)
    share = round(load / spare, 4)
    state = first_failure_state(
        (share > 1.0, "ash_load_exceeds_spare_capacity"),
        (share > LOAD_SHARE_LIMIT, "restrict_to_light_traffic"),
        (wet_share > 0.5 and depth_mm >= GRIP_LOSS_MM, "grip_lost_wet_ash"),
        (depth_mm >= GRIP_LOSS_MM, "removal_due"),
        ok_state="ash_light",
    )
    return state_result(
        state,
        ash_load_kpa=load,
        spare_capacity_share=share,
        removal_volume_m3=removal_volume_m3(depth_mm=depth_mm, deck_area_m2=deck_area_m2),
    )
