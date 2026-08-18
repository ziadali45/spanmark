"""Recycled aggregate: crushed demolition concrete reused.

Recycled concrete aggregate replaces virgin stone
in sub-base and low-grade concrete. Replacement
share and absorption state suitability.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def replacement_suitability(
    *,
    application: str,
    replacement_share: float,
    water_absorption_share: float,
) -> dict[str, Any]:
    """Whether recycled aggregate suits the application.

    Structural concrete tolerates little recycled
    content; sub-base tolerates most. Absorption
    states mix water correction needed.
    """
    limits = {"structural": 0.2, "blinding": 0.5, "sub_base": 1.0, "fill": 1.0}
    if application not in limits:
        raise ValidationError(f"unknown application {application}")
    if not 0.0 <= replacement_share <= 1.0:
        raise ValidationError("replacement share must be in [0, 1]")
    if not 0.0 <= water_absorption_share <= 0.2:
        raise ValidationError("absorption share out of range")
    limit = limits[application]
    if replacement_share > limit:
        state = "replacement_share_exceeds_application_limit"
    elif water_absorption_share > 0.07:
        state = "high_absorption_presoak_required"
    else:
        state = "recycled_aggregate_suitable"
    return {
        "state": state,
        "application_limit": limit,
        "replacement_share": replacement_share,
    }


def virgin_saving(
    *,
    total_aggregate_t: float,
    replacement_share: float,
    haul_distance_saved_km: float,
) -> dict[str, Any]:
    """Virgin aggregate and haulage saved by recycling.

    On-site crushing saves quarry haul both ways;
    tonne-kilometres state transport benefit.
    """
    require_positive_fields(total_aggregate_t=total_aggregate_t)
    if not 0.0 <= replacement_share <= 1.0:
        raise ValidationError("replacement share must be in [0, 1]")
    if haul_distance_saved_km < 0.0:
        raise ValidationError("haul distance must not be negative")
    recycled_t = total_aggregate_t * replacement_share
    tonne_km_saved = recycled_t * haul_distance_saved_km
    return {
        "state": "saving_quantified",
        "recycled_tonnes": round(recycled_t, 4),
        "virgin_tonnes_saved": round(recycled_t, 4),
        "tonne_km_saved": round(tonne_km_saved, 4),
    }
