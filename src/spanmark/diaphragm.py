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
