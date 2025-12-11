"""Lateral guide bearings and wind restraint.

Guides keep the deck centred while letting it expand:
too tight and thermal force tears anchor bolts, too
loose and wind walks the deck sideways until the guide
takes the load as impact. Screening guide force, gap,
and anchor capacity names a restraint that guides
without gripping.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
    state_result,
)

# Guide gap beyond this lets lateral impact build before
# the restraint engages under gusts.
GAP_LIMIT_MM = 25.0


def guide_force_kn(*, wind_load_kn: float, centrifugal_kn: float, guide_count: int) -> float:
    """Lateral force carried by each guide bearing.

    Wind and vehicle centrifugal load share the guides
    that are actually in contact; counting every guide
    flatters the ones doing the work.
    """
    wind = require_positive(wind_load_kn, "wind_load_kn", max_value=1_000_000.0)
    centrifugal = require_finite_range(centrifugal_kn, "centrifugal_kn", 0.0, 1_000_000.0)
    count = require_count(guide_count, "guide_count", max_count=1_000)
    return round((wind + centrifugal) / count, 4)


def guide_assessment(
    *,
    wind_load_kn: float,
    centrifugal_kn: float,
    guide_count: int,
    guide_capacity_kn: float,
    gap_mm: float,
    thermal_force_kn: float,
    anchor_capacity_kn: float,
) -> dict[str, Any]:
    """Screen guide force, gap, and anchor capacity."""
    capacity = require_positive(guide_capacity_kn, "guide_capacity_kn", max_value=100_000.0)
    gap = require_finite_range(gap_mm, "gap_mm", 0.0, 1_000.0)
    thermal = require_finite_range(thermal_force_kn, "thermal_force_kn", 0.0, 1_000_000.0)
    anchor = require_positive(anchor_capacity_kn, "anchor_capacity_kn", max_value=100_000.0)
    force = guide_force_kn(
        wind_load_kn=wind_load_kn, centrifugal_kn=centrifugal_kn, guide_count=guide_count
    )
    state = first_failure_state(
        (force > capacity, "guide_capacity_exceeded"),
        (thermal > anchor, "anchor_capacity_exceeded"),
        (gap > GAP_LIMIT_MM, "guide_gap_excessive"),
    )
    return state_result(state, guide_force_kn=force)


def seismic_stop_assessment(
    *,
    deck_mass_tonnes: float,
    acceleration_g: float,
    stop_capacity_kn: float,
    stop_gap_mm: float,
    thermal_movement_mm: float,
    bumper_stiffness_kn_mm: float,
) -> dict[str, Any]:
    """Screen transverse seismic stops at the pier cap.

    Stops engage only in the earthquake: the gap must
    clear daily thermal movement yet close before the
    deck walks off its bearings, and the bumper must
    absorb impact without shearing its anchors.
    """
    mass = require_positive(deck_mass_tonnes, "deck_mass_tonnes", max_value=1_000_000.0)
    acceleration = require_positive(acceleration_g, "acceleration_g", max_value=2.0)
    capacity = require_positive(stop_capacity_kn, "stop_capacity_kn", max_value=1_000_000.0)
    gap = require_finite_range(stop_gap_mm, "stop_gap_mm", 0.0, 5_000.0)
    thermal = require_finite_range(thermal_movement_mm, "thermal_movement_mm", 0.0, 5_000.0)
    stiffness = require_positive(
        bumper_stiffness_kn_mm, "bumper_stiffness_kn_mm", max_value=10_000.0
    )
    seismic_force = mass * acceleration * GRAVITY_M_S2
    impact = stiffness * max(gap - thermal, 0.0)
    state = first_failure_state(
        (gap < thermal, "stop_gap_below_thermal"),
        (seismic_force > capacity, "stop_capacity_exceeded"),
        (impact > capacity, "bumper_impact_exceeded"),
    )
    return state_result(
        state,
        seismic_force_kn=round(seismic_force, 4),
        impact_force_kn=round(impact, 4),
    )


def guide_wear_clearance(
    *,
    installed_gap_mm: float,
    wear_rate_mm_per_year: float,
    years_in_service: float,
    lateral_demand_mm: float,
    replacement_gap_mm: float,
) -> dict[str, Any]:
    """Guide gap grown by wear against lateral demand.

    Guides wear every time wind or traffic leans the deck
    on them, and the gap they were shimmed to grows into
    travel the deck takes as impact. Screening today's
    gap — installed plus wear — against lateral demand
    and the replacement threshold states when shimming
    stops being maintenance and becomes delay.
    """
    installed = require_finite_range(installed_gap_mm, "installed_gap_mm", 0.0, 1_000.0)
    wear = require_finite_range(wear_rate_mm_per_year, "wear_rate_mm_per_year", 0.0, 100.0)
    years = require_finite_range(years_in_service, "years_in_service", 0.0, 200.0)
    demand = require_finite_range(lateral_demand_mm, "lateral_demand_mm", 0.0, 5_000.0)
    replacement = require_positive(replacement_gap_mm, "replacement_gap_mm", max_value=1_000.0)
    current_gap = installed + wear * years
    years_to_replacement = max(replacement - current_gap, 0.0) / wear if wear > 0.0 else 999.0
    state = first_failure_state(
        (current_gap >= replacement, "guide_gap_at_replacement_threshold"),
        (demand > current_gap + GAP_LIMIT_MM, "lateral_travel_beyond_guide_control"),
        (current_gap > GAP_LIMIT_MM, "guide_gap_excessive_impact_loading"),
        (years_to_replacement < 5.0, "guide_replacement_within_five_years"),
        ok_state="guide_clearance_serviceable",
    )
    return state_result(
        state,
        current_gap_mm=round(current_gap, 3),
        wear_consumed_mm=round(wear * years, 3),
        years_to_replacement=round(years_to_replacement, 2),
    )
