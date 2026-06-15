"""Railway interface: bridges over and under rail lines.

Rail possessions are scarce and derailment loads
severe. Clearance, parapet containment, and
possession planning state interface risk.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def structure_gauge_clearance(
    *,
    soffit_height_m: float,
    rail_level_m: float,
    electrification_allowance_m: float = 0.6,
    required_clearance_m: float = 5.03,
) -> dict[str, Any]:
    """Clearance under a bridge over a railway.

    Electrification needs electrical clearance above
    the structure gauge; shortfall states whether
    track lowering or reconstruction is needed.
    """
    require_positive_fields(
        soffit_height_m=soffit_height_m,
        required_clearance_m=required_clearance_m,
    )
    require_nonnegative_fields(
        rail_level_m=rail_level_m,
        electrification_allowance_m=electrification_allowance_m,
    )
    available = soffit_height_m - rail_level_m
    required = required_clearance_m + electrification_allowance_m
    margin = available - required
    if margin < 0.0:
        state = "clearance_shortfall_reconstruct_or_lower_track"
    elif margin < 0.15:
        state = "clearance_margin_tight"
    else:
        state = "clearance_adequate"
    return {
        "state": state,
        "available_clearance_m": round(available, 4),
        "margin_m": round(margin, 4),
    }


def derailment_containment(
    *,
    parapet_height_m: float,
    containment_load_kn_per_m: float,
    design_speed_kmh: float,
) -> dict[str, Any]:
    """Parapet containment for derailed trains on bridges.

    Derailment containment keeps trains on the deck;
    height and load capacity state compliance at
    line speed.
    """
    require_positive_fields(
        parapet_height_m=parapet_height_m,
        containment_load_kn_per_m=containment_load_kn_per_m,
        design_speed_kmh=design_speed_kmh,
    )
    required_load = 100.0 if design_speed_kmh > 160.0 else 60.0
    height_ok = parapet_height_m >= 1.15
    load_ok = containment_load_kn_per_m >= required_load
    if height_ok and load_ok:
        state = "derailment_containment_adequate"
    elif not height_ok:
        state = "parapet_too_low_for_containment"
    else:
        state = "containment_load_capacity_short"
    return {
        "state": state,
        "required_load_kn_per_m": required_load,
    }
