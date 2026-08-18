"""Suicide prevention barriers on high bridges.

Barriers and nets at known sites prevent deaths.
Height, climb resistance, and coverage state
deterrence effectiveness.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def barrier_effectiveness(
    *,
    barrier_height_m: float,
    coverage_share: float,
    climb_resistant: bool,
    incidents_before_per_year: float,
) -> dict[str, Any]:
    """Expected incident reduction from a prevention barrier.

    Full-height climb-resistant barriers over the
    whole span approach complete deterrence; partial
    coverage displaces rather than prevents.
    """
    require_positive_fields(barrier_height_m=barrier_height_m)
    require_nonnegative_fields(incidents_before_per_year=incidents_before_per_year)
    from spanmark.errors import ValidationError

    if not 0.0 <= coverage_share <= 1.0:
        raise ValidationError("coverage share must be in [0, 1]")
    height_factor = min(barrier_height_m / 2.5, 1.0)
    climb_factor = 1.0 if climb_resistant else 0.6
    reduction_share = coverage_share * height_factor * climb_factor * 0.95
    incidents_after = incidents_before_per_year * (1.0 - reduction_share)
    if reduction_share > 0.8:
        state = "barrier_highly_effective"
    elif reduction_share > 0.5:
        state = "barrier_partially_effective_extend_coverage"
    else:
        state = "barrier_weak_redesign"
    return {
        "state": state,
        "reduction_share": round(reduction_share, 4),
        "expected_incidents_after": round(incidents_after, 4),
    }


def net_projection(
    *,
    drop_height_m: float,
    net_width_m: float = 5.0,
) -> dict[str, Any]:
    """Safety net projection below deck edge.

    Nets catch falls clear of the structure; width
    against drop states interception reliability.
    """
    require_positive_fields(drop_height_m=drop_height_m, net_width_m=net_width_m)
    ratio = net_width_m / drop_height_m
    if ratio > 0.3:
        state = "net_projection_generous"
    elif ratio > 0.15:
        state = "net_projection_adequate"
    else:
        state = "net_projection_narrow_widen"
    return {
        "state": state,
        "width_to_drop_ratio": round(ratio, 4),
    }
