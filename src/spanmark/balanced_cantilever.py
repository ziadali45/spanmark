"""Balanced cantilever construction: traveller cycles.

Cantilever segments balance about piers until
closure. Unbalanced moment and traveller weight
state temporary stability.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def unbalanced_moment(
    *,
    segment_weight_t: float,
    cantilever_length_m: float,
    traveller_weight_t: float = 80.0,
) -> dict[str, Any]:
    """Unbalanced moment from one extra segment.

    One segment ahead on one side creates the design
    unbalanced moment for pier temporary works.
    """
    require_positive_fields(
        segment_weight_t=segment_weight_t,
        cantilever_length_m=cantilever_length_m,
        traveller_weight_t=traveller_weight_t,
    )
    moment_t_m = (segment_weight_t + traveller_weight_t) * cantilever_length_m
    if moment_t_m > 10_000.0:
        state = "unbalanced_moment_large_temporary_fixity_needed"
    elif moment_t_m > 5_000.0:
        state = "unbalanced_moment_material"
    else:
        state = "unbalanced_moment_modest"
    return {
        "state": state,
        "unbalanced_moment_t_m": round(moment_t_m, 4),
        "unbalanced_moment_knm": round(moment_t_m * 9.81, 4),
    }


def closure_pour(
    *,
    closure_length_m: float,
    cross_section_area_m2: float,
    temperature_swing_c: float,
) -> dict[str, Any]:
    """Closure segment pour timing and locking force.

    Closure concrete locks cantilever tips; pour at
    low temperature avoids thermal cracking.
    """
    require_positive_fields(
        closure_length_m=closure_length_m,
        cross_section_area_m2=cross_section_area_m2,
    )
    require_nonnegative_fields(temperature_swing_c=temperature_swing_c)
    volume_m3 = closure_length_m * cross_section_area_m2
    if temperature_swing_c > 15.0:
        state = "closure_temperature_swing_high_lock_tips"
    elif temperature_swing_c > 10.0:
        state = "closure_pour_at_night"
    else:
        state = "closure_conditions_favourable"
    return {
        "state": state,
        "closure_volume_m3": round(volume_m3, 4),
    }
