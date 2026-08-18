"""Cycle infrastructure on bridges: widths and segregation.

Shared footways fail cyclists and pedestrians
alike. Width by flow and segregation choice state
design quality.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def cycle_track_width(
    *,
    peak_cycles_per_hour: float,
    two_way: bool = True,
    pedestrian_flow_per_hour: float = 0.0,
) -> dict[str, Any]:
    """Required cycle track width by peak flow.

    Higher flows need overtaking width; shared use
    with pedestrians widens the requirement further.
    """
    require_positive_fields(peak_cycles_per_hour=peak_cycles_per_hour)
    if pedestrian_flow_per_hour < 0.0:
        raise ValidationError("pedestrian flow must not be negative")
    if peak_cycles_per_hour > 300.0:
        base_width = 3.5
    elif peak_cycles_per_hour > 150.0:
        base_width = 3.0
    elif peak_cycles_per_hour > 50.0:
        base_width = 2.5
    else:
        base_width = 2.0
    if not two_way:
        base_width = max(1.5, base_width - 1.0)
    shared_width = base_width + (1.5 if pedestrian_flow_per_hour > 50.0 else 0.0)
    if pedestrian_flow_per_hour > 200.0:
        state = "segregation_required_not_shared"
    elif pedestrian_flow_per_hour > 50.0:
        state = "shared_use_wide_track_needed"
    else:
        state = "cycle_track_width_specified"
    return {
        "state": state,
        "cycle_track_width_m": base_width,
        "shared_width_m": shared_width,
    }


def gradient_energy(
    *,
    rise_m: float,
    ramp_length_m: float,
    cyclist_mass_kg: float = 85.0,
) -> dict[str, Any]:
    """Climbing energy and gradient for cycle ramps.

    Steep ramps deter cycling more than distance;
    gradient states whether switchbacks are needed.
    """
    require_positive_fields(
        rise_m=rise_m,
        ramp_length_m=ramp_length_m,
        cyclist_mass_kg=cyclist_mass_kg,
    )
    gradient = rise_m / ramp_length_m
    energy_kj = cyclist_mass_kg * 9.81 * rise_m / 1000.0
    if gradient > 0.05:
        state = "gradient_too_steep_for_cycling"
    elif gradient > 0.03:
        state = "gradient_demanding"
    else:
        state = "gradient_comfortable"
    return {
        "state": state,
        "gradient_share": round(gradient, 4),
        "climbing_energy_kj": round(energy_kj, 4),
    }
