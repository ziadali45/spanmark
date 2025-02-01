"""Cathodic protection systems: potentials, current, anode life.

Steel in concrete and buried steel corrode where the protective
current does not reach. Each registered system states the zone it
protects, the current it was designed to deliver, and how long its
anodes last, so a potential reading can be judged against the
protection criterion instead of recorded and forgotten.

Potentials are measured against a copper/copper-sulfate reference
electrode and are negative by convention. The planning criteria
used here are stated once: at or below -850 mV the steel is
protected, above that it is not, and below -1100 mV the excess
current risks coating disbondment and hydrogen damage, so more
negative is not simply better.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark import planning
from spanmark.registers import (
    RegisterSpec,
    assessed_identity,
    attention_summary,
    component_values,
    create_component,
    in_service_row,
    latest_reading_sql,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    HOURS_PER_YEAR,
    first_failure_state,
    life_due_on,
    parse_date,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
)

SYSTEM_TYPES = ("impressed_current", "galvanic", "hybrid")
# Potential at or below which steel counts as protected, millivolts.
PROTECTION_POTENTIAL_MV = -850.0
# Potential below which overprotection damage becomes the concern.
OVERPROTECTION_POTENTIAL_MV = -1100.0
_SPEC = RegisterSpec("cathodic_systems", "cathodic_readings", "cathodic system", "cathodic_system")
# Anode renewal planning cost per system type, cents, including
# access and recommissioning readings.
RENEWAL_CENTS: dict[str, int] = {
    "impressed_current": 4_200_000,
    "galvanic": 2_600_000,
    "hybrid": 3_500_000,
}


def protection_margin_mv(potential_mv: float) -> float:
    """Millivolts of headroom beyond the protection criterion.

    Positive means the steel sits that far below -850 mV; negative
    is the shortfall an operator must close by raising current or
    renewing anodes. Reporting the margin, not just the state, is
    what lets a zone drifting toward the criterion be caught while
    it is still protected.
    """
    return round(PROTECTION_POTENTIAL_MV - potential_mv, 1)


def register_system(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    zone: str,
    system_type: str,
    protected_area_m2: float,
    design_current_a: float,
    anode_life_years: int,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        zone,
        installed_on,
        system_type=require_choice(system_type, "system_type", SYSTEM_TYPES),
        protected_area_m2=require_positive(protected_area_m2, "protected_area_m2"),
        design_current_a=require_positive(design_current_a, "design_current_a", max_value=500.0),
        anode_life_years=require_int_range(anode_life_years, "anode_life_years", 1, 60),
        place_key="zone",
    )
    return create_component(store, _SPEC, values, actor)


def record_potential(
    store: Store,
    *,
    actor: str,
    system_id: int,
    measured_on: str,
    potential_mv: float,
    current_a: float,
    measured_by: str,
) -> dict[str, Any]:
    potential_mv = require_finite_range(potential_mv, "potential_mv", -3000.0, 1000.0)
    current_a = require_finite_range(current_a, "current_a", 0.0, 500.0)
    values = reading_values(
        "system_id",
        system_id,
        measured_on,
        measured_by,
        potential_mv=float(potential_mv),
        current_a=float(current_a),
    )
    detail = f"system {system_id} potential {potential_mv:g} mV at {current_a:g} A"
    return record_reading(store, _SPEC, system_id, values, actor, detail)


def list_systems(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("cathodic_systems", bridge_id)


def transition_system(store: Store, *, actor: str, system_id: int, status: str) -> dict[str, Any]:
    """Retire a cathodic system as replaced or removed; no return.

    A renewed anode set is registered fresh so its anode-life clock
    and design current describe the new installation, while the old
    system's potential history stays attached to the old entry.
    """
    return transition_register(store, _SPEC, system_id, actor, status)


# Anodes inside two years of their design life join the renewal
# programme conversation before they stop delivering current.
ANODE_DUE_SOON_DAYS = 730

_LATEST_POTENTIAL_SQL = latest_reading_sql(_SPEC, "system_id", ("potential_mv", "current_a"))


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    due = life_due_on(str(row["installed_on"]), "installed_on", int(row["anode_life_years"]))
    remaining = (parse_date(due, "anode_due_on") - parse_date(as_of, "as_of")).days
    potential = float(row["potential_mv"]) if row["potential_mv"] is not None else None
    current = float(row["current_a"]) if row["current_a"] is not None else None
    state = first_failure_state(
        (remaining < 0, "anode_overdue"),
        (potential is None, "no_reading"),
        (potential is not None and potential < OVERPROTECTION_POTENTIAL_MV, "overprotected"),
        (potential is not None and potential > PROTECTION_POTENTIAL_MV, "underprotected"),
        (remaining <= ANODE_DUE_SOON_DAYS, "anode_due_soon"),
        ok_state="protected",
    )
    area = float(row["protected_area_m2"])
    assessed = assessed_identity(row, "system_id", "system_type")
    assessed.update(
        {
            "zone": row["zone"],
            "anode_due_on": due,
            "anode_remaining_days": remaining,
            "latest_potential_mv": potential,
            "protection_margin_mv": (
                protection_margin_mv(potential) if potential is not None else None
            ),
            "latest_current_a": current,
            "current_density_ma_m2": (
                round(current * 1000.0 / area, 2) if current is not None else None
            ),
            "design_current_fraction": (
                round(current / float(row["design_current_a"]), 3) if current is not None else None
            ),
            "state": state,
            "renewal_cents": RENEWAL_CENTS[str(row["system_type"])],
        }
    )
    return assessed


def system_assessment(store: Store, system_id: int, *, as_of: str) -> dict[str, Any]:
    row = in_service_row(
        store, "cathodic_systems", system_id, _LATEST_POTENTIAL_SQL, "cathodic system"
    )
    return _assess(row, as_of)


def cathodic_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Systems failing protection or past anode life, worst first.

    Underprotection means steel is corroding now, so it ranks ahead
    of overprotection damage and overdue anodes whose latest
    potential may still be holding.
    """
    parse_date(as_of, "as_of")
    rows = store.fetch_all(_LATEST_POTENTIAL_SQL, (None, None))
    assessed = [_assess(row, as_of) for row in rows]
    rank = {"underprotected": 0, "overprotected": 1, "anode_overdue": 2}
    urgent = [row for row in assessed if row["state"] in rank]
    urgent.sort(key=lambda row: (rank[str(row["state"])], int(row["system_id"])))
    return attention_summary("systems_checked", assessed, urgent)


def anode_renewal_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Anode renewals due within the horizon, costed by due year."""
    rows = store.fetch_all(_LATEST_POTENTIAL_SQL, (None, None))
    return planning.due_programme(
        [_assess(row, as_of) for row in rows],
        as_of=as_of,
        horizon_years=horizon_years,
        remaining_key="anode_remaining_days",
        due_key="anode_due_on",
        cents_key="renewal_cents",
        summary_key="systems_due",
    )


# Current density bare steel demands in seawater and in soil,
# milliamps per square metre; coated steel demands a share of
# the bare figure set by coating breakdown.
BARE_CURRENT_DENSITY_MA_M2 = {"seawater": 120.0, "soil": 20.0, "concrete": 15.0}
# Charge a kilogram of zinc anode delivers before it is spent,
# ampere-hours, at practical utilisation.
ZINC_CAPACITY_AH_KG = 780.0


def current_demand_a(
    *,
    protected_area_m2: float,
    environment: str,
    coating_breakdown_pct: float,
) -> float:
    """Protection current a zone demands, in amperes.

    Bare steel takes the full density for its environment;
    coated steel takes it only where the coating has broken
    down, which is why recoating and cathodic protection are
    one budget conversation, not two.
    """
    area = require_positive(protected_area_m2, "protected_area_m2", max_value=1_000_000.0)
    require_choice(environment, "environment", BARE_CURRENT_DENSITY_MA_M2)
    breakdown = require_finite_range(coating_breakdown_pct, "coating_breakdown_pct", 0.0, 100.0)
    density = BARE_CURRENT_DENSITY_MA_M2[environment]
    return round(area * density * breakdown / 100.0 / 1000.0, 4)


def anode_life_years(*, anode_mass_kg: float, current_a: float) -> float:
    """Years a zinc anode mass lasts delivering the stated current.

    Faraday's law with a practical capacity: mass times charge
    per kilogram over the current drawn. Undersized anodes do
    not fail dramatically; they simply run out early and the
    potential drifts back above the protection criterion.
    """
    mass = require_positive(anode_mass_kg, "anode_mass_kg", max_value=100_000.0)
    current = require_positive(current_a, "current_a", max_value=10_000.0)
    return round(mass * ZINC_CAPACITY_AH_KG / (current * HOURS_PER_YEAR), 2)


def anode_count_assessment(
    *,
    protected_area_m2: float,
    environment: str,
    coating_breakdown_pct: float,
    anode_mass_kg: float,
    design_life_years: float,
) -> dict[str, Any]:
    """Screen anode count for area, demand, and design life.

    Count follows from total charge over the design life
    divided by what one anode delivers; spacing then falls
    out of area per anode, and wide spacing leaves the
    steel between anodes under-protected.
    """
    area = require_positive(protected_area_m2, "protected_area_m2", max_value=1_000_000.0)
    life = require_positive(design_life_years, "design_life_years", max_value=100.0)
    demand = current_demand_a(
        protected_area_m2=area,
        environment=environment,
        coating_breakdown_pct=coating_breakdown_pct,
    )
    if demand > 0:
        single_life = anode_life_years(anode_mass_kg=anode_mass_kg, current_a=demand)
        count = max(1, math.ceil(life / single_life))
    else:
        count = 1
    return {
        "current_demand_a": demand,
        "anode_count": count,
        "area_per_anode_m2": round(area / count, 2),
        "state": "acceptable" if demand > 0 else "no_demand",
    }
