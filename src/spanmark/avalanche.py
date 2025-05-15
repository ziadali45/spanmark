"""Avalanche paths over bridge approaches.

Mountain crossings sit where valleys funnel snow; a slab
released above the approach road arrives as dense flow
that buries lanes and as a powder cloud that pushes on
parapets and signs well beyond the deposit. Screening
states the released volume, whether runout reaches the
road, and the powder pressure the furniture must survive.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    dynamic_pressure_kpa,
    first_failure_state,
    require_finite_range,
    require_positive,
    runout_distance_m,
    state_result,
)

# Powder-cloud density in the dilute layer, kilograms per
# cubic metre; two orders below the dense core.
POWDER_DENSITY_KG_M3 = 10.0
# Runout ratio: horizontal reach per unit of vertical drop
# for a large dry slab on an open path, screening value.
RUNOUT_RATIO = 2.5
# Pressure that strips signs and light parapet panels,
# kilopascals, well below structural damage.
FURNITURE_PRESSURE_KPA = 1.0


def release_volume_m3(
    *, slab_area_m2: float, slab_depth_m: float, entrainment_share: float
) -> float:
    """Snow volume in motion once entrainment joins the slab.

    The released slab is the seed, not the avalanche; weak
    snow along the track is picked up and can double the
    moving mass before the road is reached.
    """
    area = require_positive(slab_area_m2, "slab_area_m2", max_value=10_000_000.0)
    depth = require_positive(slab_depth_m, "slab_depth_m", max_value=10.0)
    entrainment = require_finite_range(entrainment_share, "entrainment_share", 0.0, 3.0)
    return round(area * depth * (1.0 + entrainment), 1)


def powder_pressure_kpa(*, front_speed_m_s: float) -> float:
    """Dynamic pressure of the powder cloud at the road.

    Pressure grows with speed squared, so the fast dilute
    front, not the slow dense core, is what tears at signs
    and light cladding across the whole deck width.
    """
    speed = require_finite_range(front_speed_m_s, "front_speed_m_s", 0.0, 100.0)
    return round(dynamic_pressure_kpa(density_kg_m3=POWDER_DENSITY_KG_M3, speed_m_s=speed), 3)


def avalanche_assessment(
    *,
    slab_area_m2: float,
    slab_depth_m: float,
    entrainment_share: float,
    vertical_drop_m: float,
    distance_to_road_m: float,
    front_speed_m_s: float,
    deposit_depth_capacity_m: float,
) -> dict[str, Any]:
    """Screen one avalanche path against the approach road.

    Runout decides whether snow reaches the carriageway at
    all; deposit depth against the clearing capacity and
    powder pressure against the furniture decide what the
    crossing looks like afterwards.
    """
    drop = require_positive(vertical_drop_m, "vertical_drop_m", max_value=5_000.0)
    distance = require_positive(distance_to_road_m, "distance_to_road_m", max_value=20_000.0)
    capacity = require_positive(
        deposit_depth_capacity_m, "deposit_depth_capacity_m", max_value=50.0
    )
    volume = release_volume_m3(
        slab_area_m2=slab_area_m2,
        slab_depth_m=slab_depth_m,
        entrainment_share=entrainment_share,
    )
    runout = runout_distance_m(vertical_drop_m=drop, runout_ratio=RUNOUT_RATIO)
    # Deposit spreads over the last tenth of the runout
    # across a nominal 20 m road corridor.
    deposit_depth = volume / max(runout * 0.1 * 20.0, 1.0) if runout > distance else 0.0
    pressure = powder_pressure_kpa(front_speed_m_s=front_speed_m_s)
    state = first_failure_state(
        (runout > distance and deposit_depth > capacity, "road_buried"),
        (runout > distance, "deposit_on_road"),
        (pressure > FURNITURE_PRESSURE_KPA, "powder_reaches_road"),
        (runout > 0.8 * distance, "runout_close"),
        ok_state="path_clear_of_road",
    )
    return state_result(
        state,
        release_volume_m3=volume,
        runout_m=round(runout, 1),
        runout_margin_m=round(distance - runout, 1),
        deposit_depth_m=round(deposit_depth, 2),
        powder_pressure_kpa=pressure,
        front_speed_kmh=round(front_speed_m_s * 3.6, 1),
        alpha_angle_deg=round(math.degrees(math.atan(1.0 / RUNOUT_RATIO)), 2),
    )
