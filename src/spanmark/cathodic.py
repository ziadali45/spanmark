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

from typing import Any

from spanmark import planning
from spanmark.errors import ValidationError
from spanmark.registers import (
    assessed_identity,
    component_values,
    reading_values,
    transition_component,
)
from spanmark.store import Store
from spanmark.validation import (
    life_due_on,
    parse_date,
    require_choice,
    require_finite_range,
    require_horizon_years,
    require_int_range,
    require_positive,
    require_text,
)

SYSTEM_TYPES = ("impressed_current", "galvanic", "hybrid")
# Potential at or below which steel counts as protected, millivolts.
PROTECTION_POTENTIAL_MV = -850.0
# Potential below which overprotection damage becomes the concern.
OVERPROTECTION_POTENTIAL_MV = -1100.0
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
        zone=require_text(zone, "zone"),
        system_type=require_choice(system_type, "system_type", SYSTEM_TYPES),
        protected_area_m2=require_positive(protected_area_m2, "protected_area_m2"),
        design_current_a=require_positive(design_current_a, "design_current_a", max_value=500.0),
        anode_life_years=require_int_range(anode_life_years, "anode_life_years", 1, 60),
        installed_on=parse_date(installed_on, "installed_on").isoformat(),
    )
    return store.create_on_bridge(
        "cathodic_systems", values, actor, "cathodic_system", label="cathodic system"
    )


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
    return store.create_reading(
        "cathodic_systems",
        system_id,
        "cathodic system",
        "cathodic_readings",
        values,
        actor,
        "cathodic_system",
        detail,
        "reading",
    )


def list_systems(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("cathodic_systems", bridge_id)


def transition_system(store: Store, *, actor: str, system_id: int, status: str) -> dict[str, Any]:
    """Retire a cathodic system as replaced or removed; no return.

    A renewed anode set is registered fresh so its anode-life clock
    and design current describe the new installation, while the old
    system's potential history stays attached to the old entry.
    """
    return transition_component(
        store, "cathodic_systems", system_id, actor, status, "cathodic_system"
    )


# Anodes inside two years of their design life join the renewal
# programme conversation before they stop delivering current.
ANODE_DUE_SOON_DAYS = 730

_LATEST_POTENTIAL_SQL = """
SELECT cs.*, b.code AS bridge_code,
       r.measured_on AS reading_on, r.potential_mv AS potential_mv,
       r.current_a AS current_a
FROM cathodic_systems cs
JOIN bridges b ON b.id = cs.bridge_id
LEFT JOIN cathodic_readings r ON r.id = (
    SELECT r2.id FROM cathodic_readings r2
    WHERE r2.system_id = cs.id
    ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
)
WHERE cs.status = 'in_service' AND (? IS NULL OR cs.id = ?)
ORDER BY b.code, cs.code
"""


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    due = life_due_on(str(row["installed_on"]), "installed_on", int(row["anode_life_years"]))
    remaining = (parse_date(due, "anode_due_on") - parse_date(as_of, "as_of")).days
    potential = float(row["potential_mv"]) if row["potential_mv"] is not None else None
    current = float(row["current_a"]) if row["current_a"] is not None else None
    if remaining < 0:
        state = "anode_overdue"
    elif potential is None:
        state = "no_reading"
    elif potential < OVERPROTECTION_POTENTIAL_MV:
        state = "overprotected"
    elif potential > PROTECTION_POTENTIAL_MV:
        state = "underprotected"
    elif remaining <= ANODE_DUE_SOON_DAYS:
        state = "anode_due_soon"
    else:
        state = "protected"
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
    store.require_row("cathodic_systems", system_id)
    row = store.fetch_one(_LATEST_POTENTIAL_SQL, (system_id, system_id))
    if row is None:
        raise ValidationError("cathodic system is not in service")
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
    return {"systems_checked": len(assessed), "needing_attention": len(urgent), "items": urgent}


def anode_renewal_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Anode renewals due within the horizon, costed by due year."""
    horizon_years = require_horizon_years(horizon_years)
    rows = store.fetch_all(_LATEST_POTENTIAL_SQL, (None, None))
    assessed = [_assess(row, as_of) for row in rows]
    due = [row for row in assessed if int(row["anode_remaining_days"]) <= horizon_years * 366]
    due.sort(key=lambda row: (str(row["anode_due_on"]), str(row["bridge_code"])))
    total, by_year = planning.costed_by_year(due, "anode_due_on", "renewal_cents")
    return {
        "as_of": as_of,
        "horizon_years": horizon_years,
        "systems_due": len(due),
        "total_cents": total,
        "by_year_cents": by_year,
        "items": due,
    }
