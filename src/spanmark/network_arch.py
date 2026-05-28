"""Network arches: inclined hangers crossing each other.

Crossing hangers stiffen the arch against
asymmetric load and cut rib bending. Hanger angle,
crossing count, and relaxation decide efficiency.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def hanger_efficiency(
    *,
    hanger_angle_deg: float,
    hangers_crossing: int,
    deck_load_kn_per_m: float,
    hanger_spacing_m: float,
) -> dict[str, Any]:
    """Vertical stiffness share from inclined crossing hangers.

    Inclined hangers carry vertical load through the
    sine of their angle and share it across crossings;
    efficiency states tension against vertical hangers.
    """
    require_positive_fields(
        deck_load_kn_per_m=deck_load_kn_per_m,
        hanger_spacing_m=hanger_spacing_m,
    )
    if not 0.0 < hanger_angle_deg < 90.0:
        raise ValidationError("hanger angle must be in (0, 90)")
    if hangers_crossing < 1:
        raise ValidationError("at least one crossing hanger is required")
    vertical_load = deck_load_kn_per_m * hanger_spacing_m
    tension = vertical_load / (hangers_crossing * math.sin(math.radians(hanger_angle_deg)))
    efficiency = math.sin(math.radians(hanger_angle_deg)) ** 2
    if hanger_angle_deg < 40.0:
        state = "hangers_flat_tension_penalty"
    elif hangers_crossing >= 3:
        state = "network_action_strong"
    else:
        state = "network_action_moderate"
    return {
        "state": state,
        "hanger_tension_kn": round(tension, 4),
        "vertical_efficiency": round(efficiency, 4),
    }


def relaxation_check(
    *,
    hanger_tensions_kn: list[float],
    min_tension_share: float = 0.1,
) -> dict[str, Any]:
    """Hangers at risk of going slack under asymmetric load.

    Network hangers must stay in tension; slack
    hangers buckle their sockets and shed load to
    neighbours. The check counts near-slack hangers.
    """
    if not hanger_tensions_kn:
        raise ValidationError("at least one hanger tension is required")
    peak = max(hanger_tensions_kn)
    require_positive_fields(peak_tension_kn=peak)
    threshold = min_tension_share * peak
    slack = [tension for tension in hanger_tensions_kn if tension <= threshold]
    state = "hangers_at_risk_of_slack" if slack else "all_hangers_taut"
    return {
        "state": state,
        "hangers_total": len(hanger_tensions_kn),
        "hangers_near_slack": len(slack),
        "min_tension_kn": round(min(hanger_tensions_kn), 4),
        "peak_tension_kn": round(peak, 4),
    }
