"""Post-tensioning duct grouting screening.

Grout is the tendon's corrosion defence and its bond to the
concrete. Voids left by bleeding, segregation, or a blocked
vent are where strands corrode unseen; the volume balance
between duct and pumped grout is the first evidence a duct
filled completely.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import (
    circle_area,
    first_failure_state,
    require_finite_range,
    require_positive,
)


def duct_volume_litres(
    *,
    duct_diameter_mm: float,
    duct_length_m: float,
    strand_area_mm2: float,
) -> float:
    """Net duct volume the grout must fill, litres.

    The strand bundle displaces its share; grout pumped far
    beyond this volume went somewhere else, and far below it
    left a void.
    """
    diameter = require_positive(duct_diameter_mm, "duct_diameter_mm", max_value=300.0)
    length = require_positive(duct_length_m, "duct_length_m", max_value=1_000.0)
    strand = require_finite_range(strand_area_mm2, "strand_area_mm2", 0.0, 20_000.0)
    duct_area_mm2 = circle_area(diameter)
    net_mm2 = duct_area_mm2 - strand
    if net_mm2 <= 0:
        raise ValidationError("strand_area_mm2 exceeds duct area")
    return round(net_mm2 * length / 1000.0, 2)


def grout_take_assessment(
    *,
    duct_diameter_mm: float,
    duct_length_m: float,
    strand_area_mm2: float,
    grout_pumped_litres: float,
) -> dict[str, Any]:
    """Compare pumped grout with the duct's net volume.

    A take near the theoretical volume, with grout of the
    right consistency returning at the far vent, is a filled
    duct; a short take is a void until proved otherwise.
    """
    pumped = require_finite_range(grout_pumped_litres, "grout_pumped_litres", 0.0, 100_000.0)
    theoretical = duct_volume_litres(
        duct_diameter_mm=duct_diameter_mm,
        duct_length_m=duct_length_m,
        strand_area_mm2=strand_area_mm2,
    )
    ratio = pumped / theoretical if theoretical else float("inf")
    if ratio < 0.95:
        state = "under_grouted"
    elif ratio > 1.3:
        state = "excess_take_investigate"
    else:
        state = "acceptable"
    return {
        "theoretical_litres": theoretical,
        "pumped_litres": pumped,
        "take_ratio": round(ratio, 3),
        "state": state,
    }


# Bleed water above this share of grout volume, after three
# hours standing, leaves a water lens at duct high points.
BLEED_LIMIT_PCT = 2.0


def bleed_assessment(*, bleed_pct: float, fluidity_seconds: float) -> dict[str, Any]:
    """Screen grout bleed and fluidity before pumping.

    Fluid enough to pump, stable enough not to segregate:
    the cone time and the bleed test judge the same mix from
    opposite ends, and both must pass before a duct is filled.
    """
    bleed = require_finite_range(bleed_pct, "bleed_pct", 0.0, 50.0)
    fluidity = require_finite_range(fluidity_seconds, "fluidity_seconds", 0.0, 300.0)
    state = first_failure_state(
        (bleed > BLEED_LIMIT_PCT, "bleed_excessive"),
        (fluidity > 25.0, "too_stiff_to_pump"),
        (fluidity < 8.0, "over_fluid_segregation_risk"),
    )
    return {
        "bleed_pct": bleed,
        "fluidity_seconds": fluidity,
        "state": state,
    }
