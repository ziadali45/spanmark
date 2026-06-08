"""External prestressing: tendons outside the concrete.

External tendons strengthen girders with deviators
and anchor blocks. Force, eccentricity, and
deviator spacing state capacity gain.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def strengthening_moment(
    *,
    tendon_force_kn: float,
    eccentricity_m: float,
    existing_moment_capacity_knm: float,
    deviator_spacing_m: float,
    span_m: float,
) -> dict[str, Any]:
    """Moment gain from external prestress at midspan.

    Force times eccentricity adds resisting moment;
    deviator spacing controls how well the tendon
    follows the deflected shape.
    """
    require_positive_fields(
        tendon_force_kn=tendon_force_kn,
        eccentricity_m=eccentricity_m,
        existing_moment_capacity_knm=existing_moment_capacity_knm,
        deviator_spacing_m=deviator_spacing_m,
        span_m=span_m,
    )
    added_moment = tendon_force_kn * eccentricity_m
    gain_share = added_moment / existing_moment_capacity_knm
    deviators = max(1, int(span_m / deviator_spacing_m))
    if gain_share > 0.4:
        state = "external_prestress_gain_large"
    elif gain_share > 0.15:
        state = "external_prestress_gain_material"
    else:
        state = "external_prestress_gain_modest"
    return {
        "state": state,
        "added_moment_knm": round(added_moment, 4),
        "capacity_gain_share": round(gain_share, 4),
        "deviators_required": deviators,
    }


def anchor_block_bursting(
    *,
    tendon_force_kn: float,
    block_width_mm: float,
    block_height_mm: float,
    concrete_strength_mpa: float,
) -> dict[str, Any]:
    """Bursting tension behind an external tendon anchor.

    Concentrated anchor force spreads into the block;
    bursting tension states transverse reinforcement
    the anchor zone needs.
    """
    require_positive_fields(
        tendon_force_kn=tendon_force_kn,
        block_width_mm=block_width_mm,
        block_height_mm=block_height_mm,
        concrete_strength_mpa=concrete_strength_mpa,
    )
    bearing_stress = tendon_force_kn * 1000.0 / (block_width_mm * block_height_mm)
    bursting_force = 0.25 * tendon_force_kn
    utilisation = bearing_stress / (0.6 * concrete_strength_mpa)
    if utilisation > 1.0:
        state = "anchor_bearing_overstressed"
    elif utilisation > 0.8:
        state = "anchor_bearing_margin_thin"
    else:
        state = "anchor_block_adequate"
    return {
        "state": state,
        "bearing_stress_mpa": round(bearing_stress, 4),
        "bursting_force_kn": round(bursting_force, 4),
        "utilisation": round(utilisation, 4),
    }
