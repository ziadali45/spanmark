"""Climate exposure: designing for the weather that is coming.

Historic return periods describe a climate that no longer
exists. This module shifts flood, heat, and freeze exposure
by a stated scenario delta and judges whether the margins
built into the crossing still hold, so adaptation is argued
from numbers rather than asserted from concern.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import (
    first_failure_state,
    require_cents,
    require_count,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)


def _encounter_probability(return_years: float, life_years: float) -> float:
    """Chance the return event occurs at least once in the life."""
    probability: float = 1.0 - (1.0 - 1.0 / return_years) ** life_years
    return probability


def flood_frequency_shift(
    *,
    historic_return_years: float,
    rainfall_intensity_shift_pct: float,
    design_life_years: float,
    freeboard_m: float,
    stage_rise_per_pct_m: float,
) -> dict[str, Any]:
    """Effective return period and freeboard under shifted rainfall.

    Intensity growth compresses return periods roughly with
    the square of the shift for convective storms; the stage
    rise eats freeboard linearly. Both are stated so a
    reviewer can substitute local curves for either.
    """
    historic = require_positive(historic_return_years, "historic_return_years", max_value=10_000.0)
    shift = require_finite_range(
        rainfall_intensity_shift_pct, "rainfall_intensity_shift_pct", -50.0, 100.0
    )
    life = require_positive(design_life_years, "design_life_years", max_value=200.0)
    freeboard = require_finite_range(freeboard_m, "freeboard_m", 0.0, 20.0)
    stage_rate = require_positive(stage_rise_per_pct_m, "stage_rise_per_pct_m", max_value=1.0)
    factor = (1.0 + shift / 100.0) ** 2
    effective_return = historic / factor
    encounter = _encounter_probability(effective_return, life)
    remaining_freeboard = freeboard - shift * stage_rate
    state = first_failure_state(
        (remaining_freeboard < 0.0, "freeboard_lost"),
        (encounter > 0.5, "flood_likely_in_life"),
        (remaining_freeboard < 0.3, "freeboard_thin"),
    )
    return state_result(
        state,
        effective_return_years=round(effective_return, 1),
        encounter_probability=round(encounter, 4),
        remaining_freeboard_m=round(remaining_freeboard, 3),
    )


def heat_expansion_margin(
    *,
    span_length_m: float,
    historic_max_deck_c: float,
    warming_delta_c: float,
    joint_capacity_mm: float,
    restraint_share: float,
) -> dict[str, Any]:
    """Joint movement demand when hot days get hotter.

    Steel and concrete lengthen about twelve microstrain per
    degree; a joint sized for the historic maximum with no
    margin locks solid on the first record day, and the
    restraint share turns that lock-up into force.
    """
    length = require_positive(span_length_m, "span_length_m", max_value=5_000.0)
    historic = require_finite_range(historic_max_deck_c, "historic_max_deck_c", -20.0, 80.0)
    warming = require_finite_range(warming_delta_c, "warming_delta_c", -5.0, 15.0)
    capacity = require_positive(joint_capacity_mm, "joint_capacity_mm", max_value=2_000.0)
    restraint = require_share(restraint_share, "restraint_share")
    extra_movement = length * 1_000.0 * 12e-6 * warming
    utilisation = extra_movement / capacity
    locked_force_mn = restraint * 200_000.0 * 12e-6 * warming / 1_000.0
    state = first_failure_state(
        (utilisation > 1.0, "joint_locks"),
        (utilisation > 0.7, "joint_margin_thin"),
    )
    return state_result(
        state,
        future_max_deck_c=round(historic + warming, 1),
        extra_movement_mm=round(extra_movement, 2),
        capacity_utilisation=round(utilisation, 4),
        locked_force_mn_per_m2=round(locked_force_mn, 3),
    )


def freeze_thaw_exposure(
    *,
    historic_cycles_per_year: float,
    cycle_shift_pct: float,
    deicing_salt_kg_m2_year: float,
    scaling_resistance_cycles: float,
) -> dict[str, Any]:
    """Years of scaling resistance under shifted freeze-thaw.

    Warming can raise cycle counts where winters hover near
    zero even as deep cold retreats; salt multiplies the
    damage each cycle does. Resistance stated in laboratory
    cycles converts to field years at the shifted rate.
    """
    historic = require_positive(
        historic_cycles_per_year, "historic_cycles_per_year", max_value=365.0
    )
    shift = require_finite_range(cycle_shift_pct, "cycle_shift_pct", -90.0, 200.0)
    salt = require_finite_range(deicing_salt_kg_m2_year, "deicing_salt_kg_m2_year", 0.0, 20.0)
    resistance = require_positive(
        scaling_resistance_cycles, "scaling_resistance_cycles", max_value=100_000.0
    )
    future_cycles = historic * (1.0 + shift / 100.0)
    salt_factor = 1.0 + 0.35 * math.sqrt(salt)
    field_years = resistance / (future_cycles * salt_factor)
    state = first_failure_state(
        (field_years < 15.0, "scaling_life_short"),
        (field_years < 30.0, "scaling_life_moderate"),
    )
    return state_result(
        state,
        future_cycles_per_year=round(future_cycles, 1),
        salt_damage_factor=round(salt_factor, 3),
        field_life_years=round(field_years, 1),
    )


# Euler-Mascheroni constant: the Gumbel mean sits this many
# scale units above its location parameter.
_EULER_GAMMA = 0.5772156649


def gumbel_return_level(
    *,
    annual_maxima: list[float],
    return_years: float,
    design_life_years: float,
) -> dict[str, Any]:
    """Fit a Gumbel distribution to annual maxima by moments.

    Flood peaks, wind gusts, and wave heights are annual
    maxima, and their tail is Gumbel-shaped: the mean and
    spread of the observed maxima fix location and scale,
    and the return level follows in closed form. The record
    length is reported beside the level because a hundred-
    year estimate from twelve years of data is an
    extrapolation, not a measurement.
    """
    if len(annual_maxima) < 8:
        raise ValidationError("gumbel fit needs at least 8 annual maxima")
    values = [
        require_finite_range(value, "annual_maximum", -1_000_000.0, 1_000_000.0)
        for value in annual_maxima
    ]
    period = require_positive(return_years, "return_years", max_value=100_000.0)
    life = require_positive(design_life_years, "design_life_years", max_value=200.0)
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
    scale = math.sqrt(6.0 * variance) / math.pi
    if scale == 0.0:
        raise ValidationError("annual maxima have no spread; no tail can be fitted")
    location = mean - _EULER_GAMMA * scale
    reduced_variate = -math.log(-math.log(1.0 - 1.0 / period))
    level = location + scale * reduced_variate
    encounter = _encounter_probability(period, life)
    return {
        "record_years": len(values),
        "mean_annual_maximum": round(mean, 3),
        "scale": round(scale, 3),
        "location": round(location, 3),
        "return_years": period,
        "return_level": round(level, 3),
        "encounter_probability_in_life": round(encounter, 4),
        "extrapolation_ratio": round(period / len(values), 2),
    }


def adaptation_benefit(
    *,
    adaptation_cost_cents: int,
    expected_annual_damage_cents: int,
    damage_reduction_share: float,
    horizon_years: int,
    discount_pct: float,
) -> dict[str, Any]:
    """Whether an adaptation measure pays for itself in avoided damage.

    Raising a deck or enlarging a culvert is bought once and
    earns every year the shifted climate would otherwise
    have billed. Discounting the avoided damage over the
    horizon and dividing by the build cost states the
    benefit ratio; the payback year says when the argument
    stops depending on the far future.
    """
    cost = require_cents(adaptation_cost_cents, "adaptation_cost_cents", allow_zero=False)
    damage = require_cents(expected_annual_damage_cents, "expected_annual_damage_cents")
    reduction = require_share(damage_reduction_share, "damage_reduction_share")
    horizon = require_count(horizon_years, "horizon_years", max_count=200)
    discount = require_finite_range(discount_pct, "discount_pct", 0.0, 25.0) / 100.0
    annual_benefit = damage * reduction
    present_benefit = 0.0
    payback_year: int | None = None
    for year in range(1, horizon + 1):
        present_benefit += annual_benefit / (1.0 + discount) ** year
        if payback_year is None and present_benefit >= cost:
            payback_year = year
    benefit_ratio = present_benefit / cost if cost else 0.0
    state = first_failure_state(
        (annual_benefit <= 0.0, "no_damage_avoided"),
        (benefit_ratio < 1.0, "adaptation_does_not_pay"),
        (benefit_ratio < 1.5, "adaptation_marginal"),
        ok_state="adaptation_pays",
    )
    return state_result(
        state,
        annual_benefit_cents=round(annual_benefit),
        present_benefit_cents=round(present_benefit),
        benefit_cost_ratio=round(benefit_ratio, 3),
        payback_year=payback_year,
    )
