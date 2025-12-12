"""Deck waterproofing: the membrane under the surfacing.

Waterproofing is the layer nobody sees until it fails, by
which time chlorides have had years with the deck steel.
Its life is set by temperature cycling, traffic shear through
the surfacing, and the quality of the laps. These planning
calculations screen membrane selection and renewal timing.
"""

from __future__ import annotations

from typing import Any

from spanmark.drainage import orifice_flow_l_s
from spanmark.validation import (
    first_failure_state,
    lookup_named_row,
    require_choice,
    require_finite_range,
    state_result,
)

# Design life by membrane class, years, under trafficked
# surfacing with sound laps and drainage.
MEMBRANE_LIFE_YEARS = {
    "bituminous_sheet": 25.0,
    "liquid_applied": 20.0,
    "spray_applied": 30.0,
    "mastic_asphalt": 35.0,
}
# Lap defect rate above which workmanship, not material, is
# the life-limiting factor, defects per 100 m of lap.
LAP_DEFECT_ALERT = 2.0


def membrane_remaining_life_years(
    *,
    membrane_class: str,
    age_years: float,
    lap_defects_per_100m: float,
) -> dict[str, Any]:
    """Remaining waterproofing life from age and lap quality.

    Defective laps shorten life in proportion: each defect is
    a door for water, and the membrane is only as old as its
    worst lap lets it be.
    """
    require_choice(membrane_class, "membrane_class", MEMBRANE_LIFE_YEARS)
    age = require_finite_range(age_years, "age_years", 0.0, 100.0)
    defects = require_finite_range(lap_defects_per_100m, "lap_defects_per_100m", 0.0, 100.0)
    design_life = MEMBRANE_LIFE_YEARS[membrane_class]
    defect_factor = 1.0 / (1.0 + 0.25 * defects)
    effective_life = design_life * defect_factor
    remaining = round(effective_life - age, 2)
    state = first_failure_state(
        (remaining <= 0, "renewal_overdue"),
        (defects > LAP_DEFECT_ALERT, "workmanship_limited"),
        (remaining <= 5.0, "renewal_due_soon"),
    )
    return state_result(
        state,
        membrane_class=membrane_class,
        design_life_years=design_life,
        effective_life_years=round(effective_life, 2),
        remaining_life_years=remaining,
    )


def leakage_litres_per_day(
    *,
    defect_area_mm2: float,
    ponding_head_mm: float,
    discharge_coefficient: float = 0.6,
) -> float:
    """Water leaking through a membrane defect under ponding.

    Orifice flow through the hole: a pinhole under a ponded
    deck passes litres a day onto the steel, every day it
    rains, which is why lap testing matters more than the
    membrane brand.
    """
    area = require_finite_range(defect_area_mm2, "defect_area_mm2", 0.0, 1_000_000.0)
    litres_per_second = orifice_flow_l_s(
        area_m2=area / 1_000_000.0,
        head_mm=ponding_head_mm,
        discharge_coefficient=discharge_coefficient,
    )
    return round(litres_per_second * 86_400.0, 2)


# Renewal method: surfacing removal share the method
# needs, and cost per square metre in cents including
# traffic management for the possession it demands.
RENEWAL_METHOD = (
    ("overlay_new_membrane", 0.2, 4_200),
    ("strip_and_replace", 1.0, 7_800),
    ("local_patch_repair", 0.05, 1_600),
    ("hydrodemolition_renewal", 1.0, 11_500),
)


def membrane_renewal_plan(
    *,
    membrane_class: str,
    age_years: float,
    lap_defects_per_100m: float,
    deck_area_m2: float,
    renewal_method: str,
    possession_days: float,
    delay_cost_cents_per_day: int,
) -> dict[str, Any]:
    """Renewal timing and method against remaining life.

    Renewing early wastes membrane life; renewing late
    lets chlorides spend the saving on steel. Remaining
    life against possession lead time, method cost over
    the deck, and delay cost of the possession state
    whether the plan is maintenance or procrastination
    with a budget line.
    """
    life = membrane_remaining_life_years(
        membrane_class=membrane_class,
        age_years=age_years,
        lap_defects_per_100m=lap_defects_per_100m,
    )
    area = require_finite_range(deck_area_m2, "deck_area_m2", 1.0, 1_000_000.0)
    possession = require_finite_range(possession_days, "possession_days", 0.0, 365.0)
    delay_rate = require_finite_range(
        float(delay_cost_cents_per_day), "delay_cost_cents_per_day", 0.0, 1_000_000_000.0
    )
    (_method_name, removal_share, method_rate_cents), method_known = lookup_named_row(
        RENEWAL_METHOD, renewal_method, 1
    )
    method_rate = float(method_rate_cents)
    remaining = float(life["remaining_life_years"])
    works_cost_cents = area * method_rate
    delay_cost_cents = possession * delay_rate
    renewal_verdict = first_failure_state(
        (not method_known, "renewal_method_unknown_strip_assumed"),
        (remaining <= 0.0 and renewal_method == "local_patch_repair", "patching_expired_membrane"),
        (remaining <= 0.0, "renewal_overdue_programme_now"),
        (remaining > 10.0, "renewal_a_decade_early"),
        (delay_cost_cents > works_cost_cents, "possession_delay_dominates_cost"),
        ok_state="renewal_plan_timely",
    )
    renewal_result = state_result(
        renewal_verdict,
        membrane_class=membrane_class,
        renewal_method=renewal_method,
        remaining_life_years=remaining,
        surfacing_removal_m2=round(area * removal_share, 2),
        works_cost_cents=round(works_cost_cents, 2),
        delay_cost_cents=round(delay_cost_cents, 2),
        total_cost_cents=round(works_cost_cents + delay_cost_cents, 2),
    )
    return renewal_result
