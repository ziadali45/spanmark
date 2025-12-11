"""Sediment transport past piers and through openings.

A river carries its bed with it; where the opening slows
the flow the load drops and buries what should stay clear,
and where it speeds up the bed is stripped. Screening
compares bed shear against the grain's critical shear.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_positive,
    require_share,
    state_result,
)

WATER_DENSITY_KG_M3 = 1_000.0
SEDIMENT_DENSITY_KG_M3 = 2_650.0
SHIELDS_CRITICAL = 0.047


def sediment_assessment(
    *,
    flow_depth_m: float,
    slope: float,
    grain_diameter_mm: float,
    opening_width_m: float,
    channel_width_m: float,
) -> dict[str, Any]:
    """Judge bed mobility from Shields stress at the opening."""
    depth = require_positive(flow_depth_m, "flow_depth_m", max_value=100.0)
    gradient = require_positive(slope, "slope", max_value=0.5)
    grain = require_positive(grain_diameter_mm, "grain_diameter_mm", max_value=1_000.0)
    opening = require_positive(opening_width_m, "opening_width_m", max_value=10_000.0)
    channel = require_positive(channel_width_m, "channel_width_m", max_value=10_000.0)
    shear_pa = WATER_DENSITY_KG_M3 * 9.81 * depth * gradient
    critical_pa = (
        SHIELDS_CRITICAL * (SEDIMENT_DENSITY_KG_M3 - WATER_DENSITY_KG_M3) * 9.81 * grain / 1_000.0
    )
    mobility = round(shear_pa / critical_pa, 4)
    contraction = round(opening / channel, 4)
    state = first_failure_state(
        (mobility > 3.0 and contraction < 0.7, "bed_stripping"),
        (mobility > 1.0, "bed_mobile"),
        (mobility < 0.5 and contraction < 0.7, "deposition_risk"),
    )
    return state_result(
        state,
        bed_shear_pa=round(shear_pa, 3),
        critical_shear_pa=round(critical_pa, 3),
        mobility_ratio=mobility,
        contraction_ratio=contraction,
    )


def sediment_trap_cleanout(
    *,
    annual_sediment_tonnes: float,
    capture_share: float,
    trap_capacity_m3: float,
    bulk_density_t_m3: float,
    usable_capacity_share: float,
) -> dict[str, Any]:
    """Years between cleanouts of a sediment trap at an opening.

    A trap only protects the opening while it still has
    room: captured load arrives as tonnes, occupies bulk
    volume, and the last share of capacity is unusable
    because a brim-full trap passes its load straight
    through. The interval states whether cleanout is a
    rare campaign or a standing dredging programme, and
    a trap capturing little of the load is named before
    its interval can flatter it.
    """
    load = require_positive(annual_sediment_tonnes, "annual_sediment_tonnes", max_value=1e9)
    capture = require_share(capture_share, "capture_share")
    capacity = require_positive(trap_capacity_m3, "trap_capacity_m3", max_value=1e9)
    density = require_positive(bulk_density_t_m3, "bulk_density_t_m3", max_value=3.0)
    usable = require_share(usable_capacity_share, "usable_capacity_share")
    captured_volume = load * capture / density
    interval = capacity * usable / captured_volume if captured_volume else None
    state = first_failure_state(
        (capture < 0.4, "trap_captures_little_of_load"),
        (interval is not None and interval < 2.0, "cleanout_frequent_dredging_programme"),
        (interval is not None and interval < 5.0, "cleanout_interval_short"),
        ok_state="trap_interval_workable",
    )
    return state_result(
        state,
        captured_volume_m3_per_year=round(captured_volume, 3),
        passing_tonnes_per_year=round(load * (1.0 - capture), 3),
        cleanout_interval_years=round(interval, 4) if interval is not None else None,
    )
