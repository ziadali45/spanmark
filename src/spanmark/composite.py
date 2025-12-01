"""Composite girder screening: steel and deck acting together.

A composite girder is two materials persuaded to bend as
one: concrete deck in compression, steel below in tension,
shear studs enforcing the marriage. Lose the studs and each
part bends alone at a fraction of the strength. These
planning calculations screen transformed-section demand.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
    state_result,
    utilisation_state,
)

# Modular ratio steel to concrete for short-term loading.
MODULAR_RATIO = 6.0


def transformed_width_mm(*, deck_width_mm: float, modular_ratio: float = MODULAR_RATIO) -> float:
    """Deck width expressed as equivalent steel width.

    Concrete is the softer material, so its width counts for
    a fraction in the transformed section; creep widens the
    ratio over time, which long-term checks must state.
    """
    width = require_positive(deck_width_mm, "deck_width_mm", max_value=50_000.0)
    ratio = require_finite_range(modular_ratio, "modular_ratio", 1.0, 30.0)
    return round(width / ratio, 2)


def shear_flow_kn_per_m(
    *,
    shear_kn: float,
    first_moment_m3: float,
    second_moment_m4: float,
) -> float:
    """Horizontal shear flow at the steel-concrete interface.

    The studs must transfer this flow every metre; it peaks
    near supports where shear peaks, which is why stud
    spacing tightens there.
    """
    shear = require_finite_range(shear_kn, "shear_kn", -1e7, 1e7)
    first = require_positive(first_moment_m3, "first_moment_m3", max_value=10.0)
    second = require_positive(second_moment_m4, "second_moment_m4", max_value=100.0)
    return round(abs(shear) * first / second, 2)


def stud_assessment(
    *,
    shear_flow_kn_per_m_value: float,
    stud_capacity_kn: float,
    studs_per_section: int,
    spacing_m: float,
) -> dict[str, Any]:
    """Screen shear stud spacing against interface shear flow."""
    flow = require_finite_range(shear_flow_kn_per_m_value, "shear_flow_kn_per_m", 0.0, 1e6)
    capacity = require_positive(stud_capacity_kn, "stud_capacity_kn", max_value=10_000.0)
    studs = require_count(studs_per_section, "studs_per_section", max_count=100)
    spacing = require_positive(spacing_m, "spacing_m", max_value=10.0)
    demand_per_section = flow * spacing
    section_capacity = capacity * studs
    state = utilisation_state(demand_per_section / section_capacity, over_state="studs_overloaded")
    return state_result(
        state,
        demand_per_section_kn=round(demand_per_section, 2),
        section_capacity_kn=round(section_capacity, 2),
    )


# Creep coefficient by age at loading, screening values:
# younger concrete creeps more under the same sustained load.
CREEP_BY_LOADING_AGE = (
    (7.0, 2.6),
    (28.0, 2.0),
    (90.0, 1.5),
    (365.0, 1.1),
    (3_650.0, 0.7),
)


def creep_redistribution(
    *,
    deck_width_mm: float,
    age_at_loading_days: float,
    steel_stress_mpa: float,
    steel_capacity_mpa: float,
    sustained_share: float,
) -> dict[str, Any]:
    """Long-term stress migration from deck to steel under creep.

    Concrete under sustained compression creeps, shedding
    load to the steel below it year by year. The effective
    modular ratio grows with the creep coefficient, the
    transformed deck width shrinks, and steel stress
    climbs — a girder adequate at opening can be marginal
    at year thirty without a single extra truck.
    """
    width = require_positive(deck_width_mm, "deck_width_mm", max_value=50_000.0)
    age = require_positive(age_at_loading_days, "age_at_loading_days", max_value=36_500.0)
    stress = require_positive(steel_stress_mpa, "steel_stress_mpa", max_value=2_000.0)
    capacity = require_positive(steel_capacity_mpa, "steel_capacity_mpa", max_value=2_000.0)
    sustained = require_finite_range(sustained_share, "sustained_share", 0.0, 1.0)
    creep_coefficient = CREEP_BY_LOADING_AGE[-1][1]
    for age_limit_days, coefficient in CREEP_BY_LOADING_AGE:
        if age <= age_limit_days:
            creep_coefficient = coefficient
            break
    long_term_ratio = MODULAR_RATIO * (1.0 + creep_coefficient * sustained)
    short_term_width = width / MODULAR_RATIO
    long_term_width = width / long_term_ratio
    width_loss_share = 1.0 - long_term_width / short_term_width
    migrated_stress = stress * (1.0 + width_loss_share * sustained)
    creep_utilisation = migrated_stress / capacity
    creep_verdict = first_failure_state(
        (creep_utilisation > 1.0, "creep_migration_overstresses_steel"),
        (age < 28.0 and sustained > 0.7, "early_loading_high_creep"),
        (creep_utilisation > 0.85, "long_term_steel_margin_thin"),
        (width_loss_share > 0.5, "deck_contribution_halved_by_creep"),
        ok_state="creep_redistribution_workable",
    )
    creep_result = state_result(
        creep_verdict,
        creep_coefficient=creep_coefficient,
        long_term_modular_ratio=round(long_term_ratio, 4),
        transformed_width_loss_share=round(width_loss_share, 4),
        migrated_steel_stress_mpa=round(migrated_stress, 3),
        long_term_utilisation=round(creep_utilisation, 4),
    )
    return creep_result
