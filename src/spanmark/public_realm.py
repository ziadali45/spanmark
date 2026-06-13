"""Public realm: lighting, seating, and perceived safety.

Bridges are public space, not just structure.
Lighting levels, sightlines, and maintenance
state whether people choose to cross.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def lighting_adequacy(
    *,
    average_lux: float,
    minimum_lux: float,
    route_type: str = "footway",
) -> dict[str, Any]:
    """Lighting level and uniformity against route needs.

    Uniformity matters more than average brightness
    for perceived safety; dark patches hide hazards.
    """
    require_nonnegative_fields(average_lux=average_lux, minimum_lux=minimum_lux)
    targets = {"footway": 10.0, "cycleway": 15.0, "carriageway": 20.0, "underpass": 50.0}
    if route_type not in targets:
        raise ValidationError(f"unknown route type {route_type}")
    uniformity = minimum_lux / average_lux if average_lux else 0.0
    if average_lux < targets[route_type]:
        state = "lighting_below_target"
    elif uniformity < 0.25:
        state = "lighting_uniformity_poor"
    else:
        state = "lighting_adequate"
    return {
        "state": state,
        "target_lux": targets[route_type],
        "uniformity": round(uniformity, 4),
    }


def perceived_safety_score(
    *,
    sightline_share: float,
    lighting_score: float,
    activity_level: float,
    graffiti_share: float = 0.0,
) -> dict[str, Any]:
    """Composite perceived safety for a crossing route.

    Sightlines, lighting, and other people present
    drive route choice at night more than recorded
    crime.
    """
    for value in (sightline_share, lighting_score, activity_level, graffiti_share):
        if not 0.0 <= value <= 1.0:
            raise ValidationError("scores must be in [0, 1]")
    require_positive_fields(placeholder=1.0)
    score = (
        0.35 * sightline_share
        + 0.3 * lighting_score
        + 0.25 * activity_level
        - 0.1 * graffiti_share
        + 0.1
    )
    score = max(0.0, min(1.0, score))
    if score > 0.7:
        state = "perceived_safety_good"
    elif score > 0.45:
        state = "perceived_safety_moderate"
    else:
        state = "perceived_safety_poor_redesign"
    return {
        "state": state,
        "safety_score": round(score, 4),
    }
