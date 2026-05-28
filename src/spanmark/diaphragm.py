"""Cross diaphragms: tying girders together sideways.

Diaphragms distribute eccentric load between girders
and brace flanges against lateral buckling. Spacing,
stiffness, and connection detail decide whether
girders act as a system or alone.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def load_distribution(
    *,
    girder_count: int,
    girder_spacing_m: float,
    eccentric_load_kn: float,
    eccentricity_m: float,
) -> dict[str, Any]:
    """Load share per girder with rigid diaphragm distribution.

    A rigid cross-section rotates under eccentric
    load; outer girders take more. The distribution
    states the most loaded girder for design.
    """
    if girder_count < 2:
        raise ValidationError("at least two girders are required")
    require_positive_fields(
        girder_spacing_m=girder_spacing_m,
        eccentric_load_kn=eccentric_load_kn,
    )
    positions = [
        (index - (girder_count - 1) / 2.0) * girder_spacing_m for index in range(girder_count)
    ]
    inertia = sum(position**2 for position in positions)
    shares = [
        eccentric_load_kn / girder_count + eccentric_load_kn * eccentricity_m * position / inertia
        for position in positions
    ]
    most_loaded = max(shares)
    average = eccentric_load_kn / girder_count
    distribution_factor = most_loaded / average
    if distribution_factor > 1.8:
        state = "load_distribution_highly_eccentric"
    elif distribution_factor > 1.4:
        state = "load_distribution_eccentric"
    else:
        state = "load_distribution_balanced"
    return {
        "state": state,
        "girder_shares_kn": [round(share, 4) for share in shares],
        "most_loaded_kn": round(most_loaded, 4),
        "distribution_factor": round(distribution_factor, 4),
    }


def bracing_spacing_check(
    *,
    span_m: float,
    diaphragm_spacing_m: float,
    flange_width_mm: float,
    flange_thickness_mm: float,
) -> dict[str, Any]:
    """Diaphragm spacing against flange lateral buckling.

    Compression flanges buckle sideways between brace
    points; spacing against flange slenderness states
    whether intermediate diaphragms are needed.
    """
    require_positive_fields(
        span_m=span_m,
        diaphragm_spacing_m=diaphragm_spacing_m,
        flange_width_mm=flange_width_mm,
        flange_thickness_mm=flange_thickness_mm,
    )
    radius_of_gyration_mm = flange_width_mm / 3.464
    slenderness = diaphragm_spacing_m * 1000.0 / radius_of_gyration_mm
    flange_slenderness = flange_width_mm / flange_thickness_mm
    if slenderness > 120.0:
        state = "diaphragm_spacing_too_wide_for_bracing"
    elif slenderness > 80.0:
        state = "diaphragm_spacing_marginal_bracing"
    else:
        state = "diaphragm_spacing_braces_flange"
    return {
        "state": state,
        "brace_slenderness": round(slenderness, 4),
        "flange_slenderness": round(flange_slenderness, 4),
        "diaphragms_required": max(2, int(span_m / diaphragm_spacing_m) + 1),
    }
