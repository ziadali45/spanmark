"""Climate adaptation: designing for the flood of 2070.

Rainfall intensity and sea level rise shift design
floods over a bridge life. Uplift factors state
whether today's freeboard survives tomorrow's
climate.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def flood_uplift_check(
    *,
    current_freeboard_m: float,
    rainfall_uplift_share: float,
    sea_level_rise_m: float,
    design_life_years: float,
) -> dict[str, Any]:
    """Freeboard remaining after climate uplift over life.

    Rainfall uplift raises flood level roughly in
    proportion; sea level adds directly. Remaining
    freeboard states adaptation need.
    """
    require_nonnegative_fields(
        rainfall_uplift_share=rainfall_uplift_share,
        sea_level_rise_m=sea_level_rise_m,
    )
    require_positive_fields(design_life_years=design_life_years)
    flood_rise = rainfall_uplift_share * 2.0 + sea_level_rise_m
    remaining = current_freeboard_m - flood_rise
    if remaining < 0.0:
        state = "adaptation_required_freeboard_lost"
    elif remaining < 0.5:
        state = "adaptation_watch_freeboard_thin"
    else:
        state = "freeboard_survives_uplift"
    return {
        "state": state,
        "flood_rise_m": round(flood_rise, 4),
        "remaining_freeboard_m": round(remaining, 4),
        "design_life_years": design_life_years,
    }


def temperature_range_shift(
    *,
    historic_range_c: float,
    warming_c: float,
    deck_length_m: float,
    thermal_coefficient_per_c: float = 12e-6,
) -> dict[str, Any]:
    """Extra joint movement from a warming climate range.

    Hotter extremes widen the temperature range joints
    and bearings must absorb; extra movement states
    whether existing gaps still suffice.
    """
    require_positive_fields(
        historic_range_c=historic_range_c,
        deck_length_m=deck_length_m,
        thermal_coefficient_per_c=thermal_coefficient_per_c,
    )
    if warming_c < 0.0:
        raise ValidationError("warming must not be negative")
    extra_movement_mm = deck_length_m * 1000.0 * thermal_coefficient_per_c * warming_c
    new_range = historic_range_c + warming_c
    if extra_movement_mm > 20.0:
        state = "joint_capacity_review_needed"
    else:
        state = "joint_movement_within_tolerance"
    return {
        "state": state,
        "new_temperature_range_c": round(new_range, 4),
        "extra_movement_mm": round(extra_movement_mm, 4),
    }
