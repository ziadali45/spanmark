"""Noise assessment: traffic noise at nearby receptors.

Deck joints, surfacing, and traffic mix set noise
at facades. Logarithmic addition of sources states
combined level against limits.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def combined_noise_level(*, source_levels_db: list[float]) -> dict[str, Any]:
    """Logarithmic sum of noise sources in decibels.

    Equal sources add three decibels, not double;
    the loudest source dominates and quieter ones
    barely register.
    """
    if not source_levels_db:
        raise ValidationError("at least one source is required")
    energy = sum(10.0 ** (level / 10.0) for level in source_levels_db)
    combined = 10.0 * math.log10(energy)
    loudest = max(source_levels_db)
    if combined >= 68.0:
        state = "noise_above_insulation_threshold"
    elif combined >= 63.0:
        state = "noise_elevated"
    else:
        state = "noise_ordinary"
    return {
        "state": state,
        "combined_level_db": round(combined, 4),
        "loudest_source_db": loudest,
        "sources_counted": len(source_levels_db),
    }


def distance_attenuation(
    *,
    level_at_reference_db: float,
    reference_distance_m: float,
    receptor_distance_m: float,
) -> dict[str, Any]:
    """Noise level falloff with distance from a line source.

    Traffic is a line source: level drops three
    decibels per doubling of distance, half the
    point-source rate.
    """
    require_positive_fields(
        reference_distance_m=reference_distance_m,
        receptor_distance_m=receptor_distance_m,
    )
    drop = 10.0 * math.log10(receptor_distance_m / reference_distance_m)
    level = level_at_reference_db - drop
    return {
        "state": "attenuation_computed",
        "receptor_level_db": round(level, 4),
        "drop_db": round(drop, 4),
    }
