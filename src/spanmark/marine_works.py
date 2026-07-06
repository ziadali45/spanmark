"""Marine works: cofferdams, barges, and tidal windows.

River and sea crossings constrain construction to
tides and weather. Tidal windows and barge
stability state marine programme.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def tidal_working_window(
    *,
    tidal_range_m: float,
    work_level_m: float,
    high_water_level_m: float,
) -> dict[str, Any]:
    """Hours per tide work level is exposed.

    Sinusoidal tide exposes foreshore works for part
    of each cycle; window states shift planning.
    """
    require_positive_fields(tidal_range_m=tidal_range_m)
    mean_level = high_water_level_m - tidal_range_m / 2.0
    amplitude = tidal_range_m / 2.0
    normalised = (work_level_m - mean_level) / amplitude
    if normalised >= 1.0:
        exposed_share = 1.0
    elif normalised <= -1.0:
        exposed_share = 0.0
    else:
        exposed_share = 1.0 - math.acos(normalised) / math.pi
    hours_per_tide = exposed_share * 12.42
    if hours_per_tide > 8.0:
        state = "tidal_window_generous"
    elif hours_per_tide > 4.0:
        state = "tidal_window_workable"
    else:
        state = "tidal_window_restrictive_cofferdam"
    return {
        "state": state,
        "exposed_hours_per_tide": round(hours_per_tide, 4),
        "exposed_share": round(exposed_share, 4),
    }


def barge_stability(
    *,
    barge_length_m: float,
    barge_beam_m: float,
    load_weight_t: float,
    load_height_m: float,
    lightship_weight_t: float = 200.0,
    lightship_kg_m: float = 1.5,
) -> dict[str, Any]:
    """Barge metacentric height under deck load.

    High loads raise centre of gravity; GM states
    capsize margin during lifts.
    """
    require_positive_fields(
        barge_length_m=barge_length_m,
        barge_beam_m=barge_beam_m,
        load_weight_t=load_weight_t,
        load_height_m=load_height_m,
        lightship_weight_t=lightship_weight_t,
    )
    require_nonnegative_fields(lightship_kg_m=lightship_kg_m)
    displacement_t = lightship_weight_t + load_weight_t
    draft_m = displacement_t / (barge_length_m * barge_beam_m * 1.025)
    kg_m = (lightship_weight_t * lightship_kg_m + load_weight_t * load_height_m) / displacement_t
    bm_m = barge_beam_m**2 / (12.0 * draft_m)
    gm_m = draft_m / 2.0 + bm_m - kg_m
    if gm_m < 0.3:
        state = "barge_stability_marginal_ballast"
    elif gm_m < 1.0:
        state = "barge_stability_adequate"
    else:
        state = "barge_stability_stiff"
    return {
        "state": state,
        "metacentric_height_m": round(gm_m, 4),
        "draft_m": round(draft_m, 4),
    }
