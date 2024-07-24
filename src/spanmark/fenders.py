"""Marine fenders protecting piers from vessel berthing.

A fender is a spring the pier hides behind: the vessel's berthing
energy must be absorbed as rubber deflection before the reaction
reaches the concrete, and both numbers are rated at one stated
deflection. Each fender therefore carries its rated energy,
reaction, and deflection together, plus the vessel size it was
chosen for, so an inspection reading can be judged as a share of
the rating rather than as millimetres in isolation.
"""

from __future__ import annotations

from typing import Any

from spanmark.registers import (
    RegisterSpec,
    component_values,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_choice,
    require_finite_range,
    require_positive,
    require_text,
)

FENDER_TYPES = ("cone", "cell", "arch", "cylindrical", "pneumatic", "foam_filled")
# Deflection beyond this share of the rating leaves too little
# travel for the next berthing arriving faster than planned.
HIGH_UTILISATION = 0.85
# Permanent set beyond this share of rated deflection means the
# rubber no longer returns to shape and its rating is fiction.
PERMANENT_SET_ALERT = 0.10
# Frontal panel damage beyond this share concentrates hull
# pressure on the remaining panel and the rubber behind it.
PANEL_DAMAGE_ALERT_PCT = 20.0
_SPEC = RegisterSpec("fenders", "fender_readings", "fender", "fender")


def register_fender(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    fender_type: str,
    rated_energy_kj: float,
    rated_reaction_kn: float,
    rated_deflection_mm: float,
    design_vessel_tonnes: float,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location=require_text(location, "location"),
        fender_type=require_choice(fender_type, "fender_type", FENDER_TYPES),
        rated_energy_kj=require_positive(rated_energy_kj, "rated_energy_kj", max_value=100_000.0),
        rated_reaction_kn=require_positive(
            rated_reaction_kn, "rated_reaction_kn", max_value=100_000.0
        ),
        rated_deflection_mm=require_positive(
            rated_deflection_mm, "rated_deflection_mm", max_value=5_000.0
        ),
        design_vessel_tonnes=require_positive(
            design_vessel_tonnes, "design_vessel_tonnes", max_value=1_000_000.0
        ),
        installed_on=parse_date(installed_on, "installed_on").isoformat(),
    )
    return store.create_on_bridge("fenders", values, actor, "fender", label="fender")


def record_deflection(
    store: Store,
    *,
    actor: str,
    fender_id: int,
    measured_on: str,
    deflection_mm: float,
    permanent_set_mm: float,
    panel_damage_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    deflection = require_finite_range(deflection_mm, "deflection_mm", 0.0, 5_000.0)
    values = reading_values(
        "fender_id",
        fender_id,
        measured_on,
        measured_by,
        deflection_mm=deflection,
        permanent_set_mm=require_finite_range(permanent_set_mm, "permanent_set_mm", 0.0, 5_000.0),
        panel_damage_pct=require_finite_range(panel_damage_pct, "panel_damage_pct", 0.0, 100.0),
    )
    detail = f"fender {fender_id} deflected {deflection:g} mm"
    return record_reading(store, _SPEC, fender_id, values, actor, detail)


def list_fenders(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("fenders", bridge_id)


def transition_fender(store: Store, *, actor: str, fender_id: int, status: str) -> dict[str, Any]:
    """Retire a fender as replaced or removed; no return.

    A replacement unit carries its own rating plate and rubber
    age; the old unit's permanent-set history must not be read
    as the new unit's condition.
    """
    return transition_register(store, _SPEC, fender_id, actor, status)
