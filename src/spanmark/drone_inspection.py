"""Drone inspection: coverage, resolution, and airspace.

Drones reach soffits without access plant but
cannot feel loose bolts. Coverage and image
resolution state inspection substitution limits.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def survey_coverage(
    *,
    deck_area_m2: float,
    flight_time_minutes: float,
    coverage_rate_m2_per_minute: float = 200.0,
    battery_swaps: int = 0,
) -> dict[str, Any]:
    """Deck area a drone survey can cover per visit.

    Flight endurance and battery swaps state whether
    one visit covers the structure or returns are
    needed.
    """
    require_positive_fields(
        deck_area_m2=deck_area_m2,
        flight_time_minutes=flight_time_minutes,
        coverage_rate_m2_per_minute=coverage_rate_m2_per_minute,
    )
    require_nonnegative_fields(battery_swaps=float(battery_swaps))
    total_minutes = flight_time_minutes * (battery_swaps + 1)
    coverable = total_minutes * coverage_rate_m2_per_minute
    coverage_share = min(coverable / deck_area_m2, 1.0)
    visits_required = int(deck_area_m2 / coverable) + 1 if coverable < deck_area_m2 else 1
    if coverage_share >= 1.0:
        state = "single_visit_coverage"
    elif coverage_share > 0.5:
        state = "two_visits_required"
    else:
        state = "multiple_visits_required"
    return {
        "state": state,
        "coverage_share_per_visit": round(coverage_share, 4),
        "visits_required": visits_required,
    }


def crack_detection_limit(
    *,
    standoff_distance_m: float,
    camera_resolution_megapixels: float = 20.0,
) -> dict[str, Any]:
    """Smallest crack width detectable at standoff.

    Ground sampling distance grows with standoff;
    hairline cracks need close flight or hands-on
    inspection.
    """
    require_positive_fields(
        standoff_distance_m=standoff_distance_m,
        camera_resolution_megapixels=camera_resolution_megapixels,
    )
    ground_sampling_mm = standoff_distance_m * 0.5 / (camera_resolution_megapixels / 20.0) ** 0.5
    detectable_crack_mm = ground_sampling_mm * 2.0
    if detectable_crack_mm <= 0.3:
        state = "hairline_cracks_detectable"
    elif detectable_crack_mm <= 1.0:
        state = "structural_cracks_detectable"
    else:
        state = "only_wide_cracks_detectable_fly_closer"
    return {
        "state": state,
        "detectable_crack_mm": round(detectable_crack_mm, 4),
    }
