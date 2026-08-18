"""Temporary works: falsework, propping, and platforms.

Temporary structures carry construction loads with
less redundancy than permanent ones. Prop capacity,
foundation bearing, and wind state safety.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def prop_layout(
    *,
    total_load_kn: float,
    prop_capacity_kn: float,
    load_factor: float = 1.5,
) -> dict[str, Any]:
    """Number of props required under factored load.

    Temporary works load factors cover uneven load
    sharing; prop count states layout density under
    the deck.
    """
    require_positive_fields(
        total_load_kn=total_load_kn,
        prop_capacity_kn=prop_capacity_kn,
        load_factor=load_factor,
    )
    factored = total_load_kn * load_factor
    props_required = int(factored / prop_capacity_kn) + 1
    utilisation = factored / (props_required * prop_capacity_kn)
    state = "prop_layout_tight_add_redundancy" if utilisation > 0.9 else "prop_layout_adequate"
    return {
        "state": state,
        "props_required": props_required,
        "factored_load_kn": round(factored, 4),
        "prop_utilisation": round(utilisation, 4),
    }


def falsework_foundation(
    *,
    prop_load_kn: float,
    pad_area_m2: float,
    allowable_bearing_kpa: float,
    settlement_limit_mm: float = 10.0,
    soil_modulus_mpa: float = 30.0,
) -> dict[str, Any]:
    """Pad foundation bearing and settlement under a prop.

    Ground bearing and settlement, not prop strength,
    usually govern falsework; differential settlement
    cracks the deck being built.
    """
    require_positive_fields(
        prop_load_kn=prop_load_kn,
        pad_area_m2=pad_area_m2,
        allowable_bearing_kpa=allowable_bearing_kpa,
        soil_modulus_mpa=soil_modulus_mpa,
    )
    bearing_kpa = prop_load_kn / pad_area_m2
    settlement_mm = bearing_kpa / (soil_modulus_mpa * 1000.0) * 1000.0
    if bearing_kpa > allowable_bearing_kpa:
        state = "foundation_bearing_exceeded"
    elif settlement_mm > settlement_limit_mm:
        state = "foundation_settlement_excessive"
    else:
        state = "foundation_adequate"
    if settlement_limit_mm <= 0.0:
        raise ValidationError("settlement limit must be positive")
    return {
        "state": state,
        "bearing_pressure_kpa": round(bearing_kpa, 4),
        "settlement_mm": round(settlement_mm, 4),
    }
