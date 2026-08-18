"""Fire resistance: tanker fires under and on decks.

Hydrocarbon fires heat steel fast and spall
concrete. Temperature rise and residual capacity
state whether a fire-damaged bridge reopens.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def steel_temperature_rise(
    *,
    fire_duration_minutes: float,
    section_factor_per_m: float,
    fire_temperature_c: float = 1100.0,
) -> dict[str, Any]:
    """Unprotected steel temperature in a hydrocarbon fire.

    Lumped heating toward fire temperature; slender
    sections with high surface-to-volume heat fastest
    and lose strength first.
    """
    require_nonnegative_fields(fire_duration_minutes=fire_duration_minutes)
    require_positive_fields(
        section_factor_per_m=section_factor_per_m,
        fire_temperature_c=fire_temperature_c,
    )
    time_constant = 60.0 / (section_factor_per_m / 50.0)
    temperature = fire_temperature_c * (1.0 - math.exp(-fire_duration_minutes / time_constant))
    if temperature > 600.0:
        state = "steel_strength_largely_lost"
    elif temperature > 400.0:
        state = "steel_strength_reduced"
    else:
        state = "steel_temperature_tolerable"
    return {
        "state": state,
        "steel_temperature_c": round(temperature, 4),
        "time_constant_minutes": round(time_constant, 4),
    }


def residual_capacity_share(*, peak_temperature_c: float) -> dict[str, Any]:
    """Residual steel strength share after peak temperature.

    Strength falls steeply past 400 degrees; below
    that, cooling restores most capacity and repair
    is local rather than replacement.
    """
    require_nonnegative_fields(peak_temperature_c=peak_temperature_c)
    if peak_temperature_c <= 400.0:
        share = 1.0
    elif peak_temperature_c >= 800.0:
        share = 0.1
    else:
        share = 1.0 - 0.9 * (peak_temperature_c - 400.0) / 400.0
    if share < 0.3:
        state = "member_replacement_likely"
    elif share < 0.7:
        state = "member_repair_and_retest"
    else:
        state = "member_reusable_after_inspection"
    return {
        "state": state,
        "residual_strength_share": round(share, 4),
        "peak_temperature_c": peak_temperature_c,
    }
