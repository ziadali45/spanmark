"""Galvanizing: zinc coatings and duplex systems.

Hot-dip galvanizing protects parapets, gantries,
and small steelwork. Coating thickness against
zinc loss rate states service life.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields

_ZINC_LOSS_UM_PER_YEAR = {"C2": 0.5, "C3": 1.0, "C4": 2.0, "C5": 4.0, "CX": 7.0}


def galvanizing_life(
    *,
    coating_thickness_um: float,
    environment: str,
    duplex_paint_years: float = 0.0,
) -> dict[str, Any]:
    """Years until zinc coating is consumed.

    Duplex paint over galvanizing multiplies life
    beyond the sum of parts by shielding zinc from
    direct weathering.
    """
    require_positive_fields(coating_thickness_um=coating_thickness_um)
    if environment not in _ZINC_LOSS_UM_PER_YEAR:
        raise ValidationError(f"unknown environment {environment}")
    if duplex_paint_years < 0.0:
        raise ValidationError("duplex years must not be negative")
    zinc_life = coating_thickness_um / _ZINC_LOSS_UM_PER_YEAR[environment]
    synergy = 1.5 if duplex_paint_years > 0.0 else 1.0
    total_life = (zinc_life + duplex_paint_years) * synergy
    if total_life >= 50.0:
        state = "galvanizing_life_excellent"
    elif total_life >= 25.0:
        state = "galvanizing_life_good"
    else:
        state = "galvanizing_life_short"
    return {
        "state": state,
        "zinc_life_years": round(zinc_life, 4),
        "total_life_years": round(total_life, 4),
    }


def kettle_capacity_check(
    *,
    member_length_m: float,
    member_mass_t: float,
    kettle_length_m: float = 12.0,
    crane_capacity_t: float = 10.0,
) -> dict[str, Any]:
    """Whether a member fits the galvanizing kettle.

    Oversize members need double dipping or sprayed
    zinc; mass against crane capacity states handling
    feasibility before fabrication.
    """
    require_positive_fields(
        member_length_m=member_length_m,
        member_mass_t=member_mass_t,
        kettle_length_m=kettle_length_m,
        crane_capacity_t=crane_capacity_t,
    )
    if member_mass_t > crane_capacity_t:
        state = "member_too_heavy_for_crane"
    elif member_length_m > kettle_length_m:
        state = "double_dip_or_spray_required"
    else:
        state = "single_dip_feasible"
    return {
        "state": state,
        "length_margin_m": round(kettle_length_m - member_length_m, 4),
        "mass_utilisation": round(member_mass_t / crane_capacity_t, 4),
    }
