"""Deck waterproofing: membranes that keep chlorides out.

Waterproofing failure is invisible until deck
corrosion announces it. Membrane life, lap
integrity, and drainage state renewal timing.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def membrane_remaining_life(
    *,
    membrane_age_years: float,
    design_life_years: float,
    defect_share: float,
    ponding_share: float = 0.0,
) -> dict[str, Any]:
    """Remaining waterproofing life adjusted for defects.

    Defects and ponding accelerate failure beyond
    nominal ageing; remaining life states whether
    renewal rides with the next resurfacing.
    """
    require_nonnegative_fields(membrane_age_years=membrane_age_years)
    require_positive_fields(design_life_years=design_life_years)
    if not 0.0 <= defect_share <= 1.0 or not 0.0 <= ponding_share <= 1.0:
        raise ValidationError("shares must be in [0, 1]")
    ageing_factor = 1.0 + 2.0 * defect_share + ponding_share
    effective_age = membrane_age_years * ageing_factor
    remaining = max(design_life_years - effective_age, 0.0)
    if remaining <= 0.0:
        state = "membrane_life_expired_renew"
    elif remaining < 5.0:
        state = "membrane_renewal_due_with_resurfacing"
    else:
        state = "membrane_serviceable"
    return {
        "state": state,
        "effective_age_years": round(effective_age, 4),
        "remaining_life_years": round(remaining, 4),
    }


def drainage_capacity(
    *,
    rainfall_mm_per_hour: float,
    deck_area_m2: float,
    gully_count: int,
    gully_capacity_litres_per_second: float = 5.0,
) -> dict[str, Any]:
    """Deck drainage capacity against design rainfall.

    Runoff from the deck must leave through gullies;
    shortfall ponds on the carriageway and feeds
    waterproofing defects.
    """
    require_positive_fields(
        rainfall_mm_per_hour=rainfall_mm_per_hour,
        deck_area_m2=deck_area_m2,
        gully_capacity_litres_per_second=gully_capacity_litres_per_second,
    )
    if gully_count < 1:
        raise ValidationError("at least one gully is required")
    runoff_litres_per_second = rainfall_mm_per_hour * deck_area_m2 / 3600.0
    capacity = gully_count * gully_capacity_litres_per_second
    utilisation = runoff_litres_per_second / capacity
    if utilisation > 1.0:
        state = "drainage_capacity_exceeded_ponding"
    elif utilisation > 0.8:
        state = "drainage_margin_thin"
    else:
        state = "drainage_adequate"
    return {
        "state": state,
        "runoff_litres_per_second": round(runoff_litres_per_second, 4),
        "drainage_utilisation": round(utilisation, 4),
        "gullies_required": int(runoff_litres_per_second / gully_capacity_litres_per_second) + 1,
    }
