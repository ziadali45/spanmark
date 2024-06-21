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

from spanmark.registers import component_values, reading_values, transition_component
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_choice,
    require_finite_range,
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
