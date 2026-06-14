"""Anti-climb measures: fencing, rollers, and trespass.

Railway and motorway bridges attract trespass
that endangers climbers and traffic below.
Fence height and return geometry state deterrence.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def fence_deterrence(
    *,
    fence_height_m: float,
    has_return: bool,
    mesh_aperture_mm: float,
    trespass_incidents_per_year: float,
) -> dict[str, Any]:
    """Trespass reduction from anti-climb fencing.

    Tall mesh with small apertures and an angled
    return defeats casual climbing; determined
    trespass needs detection as well.
    """
    require_positive_fields(fence_height_m=fence_height_m, mesh_aperture_mm=mesh_aperture_mm)
    require_nonnegative_fields(trespass_incidents_per_year=trespass_incidents_per_year)
    score = min(fence_height_m / 2.4, 1.0) * 0.5
    score += 0.3 if has_return else 0.0
    score += 0.2 if mesh_aperture_mm <= 25.0 else 0.05
    reduction = score * 0.9
    remaining = trespass_incidents_per_year * (1.0 - reduction)
    if score > 0.85:
        state = "fence_deterrence_strong"
    elif score > 0.6:
        state = "fence_deterrence_moderate"
    else:
        state = "fence_deterrence_weak_upgrade"
    return {
        "state": state,
        "deterrence_score": round(score, 4),
        "expected_incidents_after": round(remaining, 4),
    }


def parapet_climb_check(
    *,
    parapet_height_m: float,
    horizontal_rails: bool,
    foothold_depth_mm: float = 0.0,
) -> dict[str, Any]:
    """Whether parapet detailing invites climbing.

    Horizontal rails and deep footholds turn a
    parapet into a ladder; vertical infill denies
    grip.
    """
    require_positive_fields(parapet_height_m=parapet_height_m)
    require_nonnegative_fields(foothold_depth_mm=foothold_depth_mm)
    risk = 0.0
    risk += 0.5 if horizontal_rails else 0.0
    risk += 0.3 if foothold_depth_mm > 30.0 else 0.0
    risk += 0.2 if parapet_height_m < 1.3 else 0.0
    if risk > 0.6:
        state = "parapet_climbable_redetail"
    elif risk > 0.3:
        state = "parapet_climb_risk_moderate"
    else:
        state = "parapet_climb_resistant"
    return {
        "state": state,
        "climb_risk_score": round(risk, 4),
    }
