"""Post-tensioning tendons: prestress force, losses, and grout.

A bonded tendon hides inside its duct, so the only honest evidence
of the force still squeezing the concrete is a lift-off test at
the anchorage, the count of strands found broken, and the share
of the duct a borescope finds empty of grout. Force is judged
three ways at once: as stress against the steel's ultimate
strength, as loss against the force originally jacked in, and
against what the surviving strands can still carry.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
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

DUCT_TYPES = ("corrugated_steel", "plastic", "external_hdpe", "unbonded_sheathed")
# Service stress above this share of ultimate strength leaves too
# little margin for the next load cycle; jacking itself is allowed
# higher, but a lift-off reading is a service measurement.
SERVICE_STRESS_LIMIT = 0.70
# Prestress loss beyond this share of the jacking force means the
# section is working materially harder than it was designed to.
LOSS_ALERT_PCT = 15.0
# Ungrouted duct above this share leaves strand lengths exposed to
# corrosion with no alkaline protection around them.
VOID_ALERT_PCT = 5.0


def register_tendon(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    duct_type: str,
    strand_count: int,
    strand_area_mm2: float,
    ultimate_strength_mpa: float,
    jacking_force_kn: float,
    length_m: float,
    grouted_on: str,
    condition: int,
) -> dict[str, Any]:
    strands = require_int_range(strand_count, "strand_count", 1, 100)
    area = require_positive(strand_area_mm2, "strand_area_mm2", max_value=500.0)
    ultimate = require_positive(ultimate_strength_mpa, "ultimate_strength_mpa", max_value=3000.0)
    jacking = require_positive(jacking_force_kn, "jacking_force_kn", max_value=50_000.0)
    # Jacking past 85 percent of ultimate risks strand rupture on
    # the stressing bed, so such a record is refused, not stored.
    breaking_kn = strands * area * ultimate / 1000.0
    if jacking > 0.85 * breaking_kn:
        raise ValidationError(
            f"jacking_force_kn {jacking:g} exceeds 85 percent of the "
            f"breaking force {breaking_kn:.0f} kN for {strands} strands"
        )
    values = component_values(
        bridge_id,
        code,
        condition,
        location=require_text(location, "location"),
        duct_type=require_choice(duct_type, "duct_type", DUCT_TYPES),
        strand_count=strands,
        strand_area_mm2=area,
        ultimate_strength_mpa=ultimate,
        jacking_force_kn=jacking,
        length_m=require_positive(length_m, "length_m", max_value=2000.0),
        grouted_on=parse_date(grouted_on, "grouted_on").isoformat(),
    )
    return store.create_on_bridge("tendons", values, actor, "tendon", label="tendon")


def record_lift_off(
    store: Store,
    *,
    actor: str,
    tendon_id: int,
    measured_on: str,
    lift_off_force_kn: float,
    broken_strands: int,
    grout_void_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    force = require_positive(lift_off_force_kn, "lift_off_force_kn", max_value=50_000.0)
    broken = require_int_range(broken_strands, "broken_strands", 0, 100)
    void = require_finite_range(grout_void_pct, "grout_void_pct", 0.0, 100.0)
    tendon = store.require_row("tendons", tendon_id)
    if broken > int(tendon["strand_count"]):
        raise ValidationError(
            f"broken_strands {broken} exceeds the {tendon['strand_count']} "
            "strands this tendon was built with"
        )
    values = reading_values(
        "tendon_id",
        tendon_id,
        measured_on,
        measured_by,
        lift_off_force_kn=force,
        broken_strands=broken,
        grout_void_pct=void,
    )
    detail = f"tendon {tendon_id} lifted off at {force:g} kN, {broken} strands broken"
    return store.create_reading(
        "tendons",
        tendon_id,
        "tendon",
        "tendon_readings",
        values,
        actor,
        "tendon",
        detail,
        "reading",
    )


def list_tendons(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("tendons", bridge_id)


def transition_tendon(store: Store, *, actor: str, tendon_id: int, status: str) -> dict[str, Any]:
    """Retire a tendon as replaced or removed; no return.

    A tendon whose strands have failed is de-stressed and replaced
    whole, so its lift-off history stays with the steel that
    actually carried the load.
    """
    return transition_component(store, "tendons", tendon_id, actor, status, "tendon")
