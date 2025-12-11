"""Curing fresh deck concrete against plastic shrinkage.

Fresh concrete loses surface water to wind, heat, and dry air
faster than bleed replaces it, and the surface tears into
plastic shrinkage cracks before it ever carries load.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

# Evaporation above this rate outruns bleed; cracking is likely.
CRACKING_EVAPORATION_KG_M2_H = 1.0
# Above this rate compound or fogging starts with the screed.
CAUTION_EVAPORATION_KG_M2_H = 0.5
# Compound coverage on a broomed deck, square metres per litre.
COMPOUND_COVERAGE_M2_L = 4.0


def evaporation_rate_kg_m2_h(
    *,
    concrete_temp_c: float,
    air_temp_c: float,
    relative_humidity_share: float,
    wind_speed_kmh: float,
) -> float:
    """Surface evaporation from placing weather, ACI form.

    Hot concrete under cool dry moving air is the dangerous
    combination; each term shows the crew which lever to pull.
    """
    concrete = require_finite_range(concrete_temp_c, "concrete_temp_c", 0.0, 45.0)
    air = require_finite_range(air_temp_c, "air_temp_c", -10.0, 50.0)
    humidity = require_share(relative_humidity_share, "relative_humidity_share")
    wind = require_finite_range(wind_speed_kmh, "wind_speed_kmh", 0.0, 80.0)
    vapour_gap: float = (concrete + 18.0) ** 2.5 - humidity * (air + 18.0) ** 2.5
    return round(5.0 * vapour_gap * (wind + 4.0) * 1e-6, 4)


def compound_litres(*, deck_area_m2: float, coats: int) -> float:
    """Curing compound to order for the stated coats."""
    area = require_positive(deck_area_m2, "deck_area_m2", max_value=1_000_000.0)
    counted = require_count(coats, "coats", max_count=4)
    return round(area * counted / COMPOUND_COVERAGE_M2_L, 2)


def curing_shortfall_days(*, required_days: int, elapsed_days: int) -> int:
    """Curing days still owed; never negative once complete."""
    required = require_count(required_days, "required_days", max_count=28)
    elapsed = require_count(elapsed_days, "elapsed_days", max_count=365, min_count=0)
    return max(0, required - elapsed)


def curing_assessment(
    *,
    deck_area_m2: float,
    concrete_temp_c: float,
    air_temp_c: float,
    relative_humidity_share: float,
    wind_speed_kmh: float,
    required_days: int,
    elapsed_days: int,
) -> dict[str, Any]:
    """Judge a curing regime: evaporation risk and days owed.

    Evaporation decides the first hours, duration the first
    week, so both clocks are reported together.
    """
    rate = evaporation_rate_kg_m2_h(
        concrete_temp_c=concrete_temp_c,
        air_temp_c=air_temp_c,
        relative_humidity_share=relative_humidity_share,
        wind_speed_kmh=wind_speed_kmh,
    )
    shortfall = curing_shortfall_days(required_days=required_days, elapsed_days=elapsed_days)
    verdict = first_failure_state(
        (rate >= CRACKING_EVAPORATION_KG_M2_H, "plastic_shrinkage_risk_fog_and_cover_now"),
        (rate >= CAUTION_EVAPORATION_KG_M2_H, "apply_compound_with_the_screed"),
        (shortfall > 0, "curing_still_owed"),
        ok_state="curing_complete",
    )
    return state_result(
        verdict,
        evaporation_rate_kg_m2_h=rate,
        compound_litres_one_coat=compound_litres(deck_area_m2=deck_area_m2, coats=1),
        curing_shortfall_days=shortfall,
    )
