"""Wind comfort: pedestrians and vehicles on exposed decks.

Crosswinds close bridges to high-sided vehicles
and make footways hostile. Gust speed against
thresholds states restriction levels.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def vehicle_restriction_level(
    *,
    mean_wind_speed_ms: float,
    gust_factor: float = 1.5,
    deck_height_m: float = 20.0,
) -> dict[str, Any]:
    """Restriction level from gust speed at deck height.

    Height exposure raises wind above the reference
    measurement; gusts, not means, overturn vehicles.
    """
    require_nonnegative_fields(mean_wind_speed_ms=mean_wind_speed_ms)
    require_positive_fields(gust_factor=gust_factor, deck_height_m=deck_height_m)
    exposure = (deck_height_m / 10.0) ** 0.15
    gust_speed = mean_wind_speed_ms * gust_factor * exposure
    if gust_speed >= 35.0:
        state = "close_to_all_traffic"
    elif gust_speed >= 28.0:
        state = "close_to_high_sided_vehicles"
    elif gust_speed >= 22.0:
        state = "speed_restriction_advised"
    else:
        state = "no_wind_restriction"
    return {
        "state": state,
        "gust_speed_ms": round(gust_speed, 4),
        "exposure_factor": round(exposure, 4),
    }


def pedestrian_comfort(
    *,
    mean_wind_speed_ms: float,
    exceedance_share: float,
) -> dict[str, Any]:
    """Pedestrian comfort category from wind exceedance.

    Comfort criteria pair a speed threshold with how
    often it is exceeded; frequent strong wind makes
    a footway unusable however scenic.
    """
    require_nonnegative_fields(mean_wind_speed_ms=mean_wind_speed_ms)
    from spanmark.errors import ValidationError

    if not 0.0 <= exceedance_share <= 1.0:
        raise ValidationError("exceedance share must be in [0, 1]")
    if mean_wind_speed_ms >= 15.0 and exceedance_share > 0.05:
        state = "pedestrian_wind_uncomfortable"
    elif mean_wind_speed_ms >= 10.0:
        state = "pedestrian_wind_brisk"
    else:
        state = "pedestrian_wind_comfortable"
    return {
        "state": state,
        "mean_wind_speed_ms": mean_wind_speed_ms,
        "exceedance_share": exceedance_share,
    }
