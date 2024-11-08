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
from spanmark.prestress import STRAND_MODULUS_GPA
from spanmark.registers import (
    RegisterSpec,
    assessed_identity,
    attention_summary,
    component_values,
    in_service_row,
    latest_reading_sql,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    deviation_state,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
)

DUCT_TYPES = ("corrugated_steel", "plastic", "external_hdpe", "unbonded_sheathed")
_SPEC = RegisterSpec("tendons", "tendon_readings", "tendon", "tendon")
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
        location,
        grouted_on,
        duct_type=require_choice(duct_type, "duct_type", DUCT_TYPES),
        strand_count=strands,
        strand_area_mm2=area,
        ultimate_strength_mpa=ultimate,
        jacking_force_kn=jacking,
        length_m=require_positive(length_m, "length_m", max_value=2000.0),
        dated_key="grouted_on",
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
    return record_reading(store, _SPEC, tendon_id, values, actor, detail)


def list_tendons(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("tendons", bridge_id)


def transition_tendon(store: Store, *, actor: str, tendon_id: int, status: str) -> dict[str, Any]:
    """Retire a tendon as replaced or removed; no return.

    A tendon whose strands have failed is de-stressed and replaced
    whole, so its lift-off history stays with the steel that
    actually carried the load.
    """
    return transition_register(store, _SPEC, tendon_id, actor, status)


_LATEST_LIFT_OFF_SQL = latest_reading_sql(
    _SPEC, "tendon_id", ("lift_off_force_kn", "broken_strands", "grout_void_pct")
)


def _assess(row: dict[str, Any]) -> dict[str, Any]:
    strands = int(row["strand_count"])
    steel_area = strands * float(row["strand_area_mm2"])
    ultimate = float(row["ultimate_strength_mpa"])
    jacking = float(row["jacking_force_kn"])
    breaking_kn = steel_area * ultimate / 1000.0
    force = row["lift_off_force_kn"]
    broken = int(row["broken_strands"]) if row["broken_strands"] is not None else None
    void = float(row["grout_void_pct"]) if row["grout_void_pct"] is not None else None
    if force is None or broken is None or void is None:
        state = "no_reading"
        stress_ratio = None
        loss_pct = None
        surviving_capacity_kn = None
    else:
        force = float(force)
        # Stress is judged on the surviving steel: broken strands
        # shed their share onto the rest, which is how one failure
        # becomes a cascade if nobody is watching the ratio.
        surviving_area = (strands - broken) * float(row["strand_area_mm2"])
        stress_ratio = force * 1000.0 / surviving_area / ultimate if surviving_area else 1.0
        loss_pct = 100.0 * (jacking - force) / jacking
        surviving_capacity_kn = surviving_area * ultimate / 1000.0
        if broken > 0 and stress_ratio > SERVICE_STRESS_LIMIT:
            state = "strand_failure_overstressed"
        elif broken > 0:
            state = "broken_strands"
        elif stress_ratio > SERVICE_STRESS_LIMIT:
            state = "overstressed"
        elif loss_pct > LOSS_ALERT_PCT:
            state = "excessive_loss"
        elif void > VOID_ALERT_PCT:
            state = "grout_voids"
        else:
            state = "holding"
    assessed = assessed_identity(row, "tendon_id", "duct_type")
    assessed.update(
        {
            "location": row["location"],
            "strand_count": strands,
            "breaking_force_kn": round(breaking_kn, 1),
            "jacking_force_kn": jacking,
            "latest_lift_off_kn": float(force) if force is not None else None,
            "broken_strands": broken,
            "grout_void_pct": void,
            "stress_ratio": round(stress_ratio, 3) if stress_ratio is not None else None,
            "loss_pct": round(loss_pct, 2) if loss_pct is not None else None,
            "surviving_capacity_kn": (
                round(surviving_capacity_kn, 1) if surviving_capacity_kn is not None else None
            ),
            "state": state,
        }
    )
    return assessed


def tendon_assessment(store: Store, tendon_id: int) -> dict[str, Any]:
    row = in_service_row(store, "tendons", tendon_id, _LATEST_LIFT_OFF_SQL, "tendon")
    return _assess(row)


def tendon_attention(store: Store) -> dict[str, Any]:
    """Tendons not holding their design force, worst stress first."""
    rows = store.fetch_all(_LATEST_LIFT_OFF_SQL, (None, None))
    assessed = [_assess(row) for row in rows]
    urgent = [row for row in assessed if row["state"] not in ("holding", "no_reading")]
    urgent.sort(key=lambda row: (-float(row["stress_ratio"] or 0.0), int(row["tendon_id"])))
    return attention_summary("tendons_checked", assessed, urgent)


def jacking_elongation_mm(
    *,
    jacking_force_kn: float,
    tendon_length_m: float,
    steel_area_mm2: float,
    strand_modulus_gpa: float = STRAND_MODULUS_GPA,
) -> float:
    """Extension a tendon should show at the jack under load.

    Elongation is the site check on force: pressure gauges lie
    through friction and calibration, but a tape measure on
    the strand tail does not. Measured extension far from this
    figure means the force is not what the gauge claims.
    """
    force = require_positive(jacking_force_kn, "jacking_force_kn", max_value=100_000.0)
    length = require_positive(tendon_length_m, "tendon_length_m", max_value=1_000.0)
    area = require_positive(steel_area_mm2, "steel_area_mm2", max_value=100_000.0)
    modulus = require_positive(strand_modulus_gpa, "strand_modulus_gpa", max_value=300.0)
    # kN, m, mm2, and GPa combine to millimetres directly.
    return round(force * length * 1000.0 / (area * modulus), 2)


def elongation_assessment(
    *,
    jacking_force_kn: float,
    tendon_length_m: float,
    steel_area_mm2: float,
    measured_elongation_mm: float,
) -> dict[str, Any]:
    """Compare measured jacking extension with the predicted one.

    Agreement within a few percent accepts the tendon; a short
    extension means friction or a blockage is stealing force,
    a long one means broken wires or a wrong strand count.
    """
    measured = require_positive(
        measured_elongation_mm, "measured_elongation_mm", max_value=10_000.0
    )
    predicted = jacking_elongation_mm(
        jacking_force_kn=jacking_force_kn,
        tendon_length_m=tendon_length_m,
        steel_area_mm2=steel_area_mm2,
    )
    deviation_pct = (measured - predicted) / predicted * 100.0
    state = deviation_state(
        deviation_pct, tolerance_pct=7.0, low_state="short_extension", high_state="long_extension"
    )
    return {
        "predicted_elongation_mm": predicted,
        "measured_elongation_mm": measured,
        "deviation_pct": round(deviation_pct, 2),
        "state": state,
    }
