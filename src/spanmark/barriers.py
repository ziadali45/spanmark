"""Safety barriers: parapets and guardrails with impact records.

A barrier is only as good as its containment class and its current
state. Impact damage left unrepaired is a gap in the containment
line, so unrepaired damaged length is tracked per barrier and the
required containment is checked against the traffic the bridge
actually carries.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_choice,
    require_code,
    require_int_range,
    require_positive,
    require_text,
)

BARRIER_TYPES = ("steel_beam", "concrete_step", "wire_rope", "aluminium_rail", "timber")
SIDES = ("north", "south", "east", "west", "median", "both")
# EN 1317 containment classes in rising order of severity.
CONTAINMENT = ("N1", "N2", "H1", "H2", "H3", "H4a", "H4b")
CONTAINMENT_RANK = {name: rank for rank, name in enumerate(CONTAINMENT)}


def register_barrier(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    side: str,
    barrier_type: str,
    containment: str,
    length_m: float,
    height_m: float,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "code": require_code(code),
        "side": require_choice(side, "side", SIDES),
        "barrier_type": require_choice(barrier_type, "barrier_type", BARRIER_TYPES),
        "containment": require_choice(containment, "containment", CONTAINMENT),
        "length_m": require_positive(length_m, "length_m"),
        "height_m": require_positive(height_m, "height_m", max_value=3.0),
        "installed_on": parse_date(installed_on, "installed_on").isoformat(),
        "condition": require_int_range(condition, "condition", 0, 9),
        "status": "in_service",
    }
    with store.transaction():
        store.require_row("bridges", bridge_id)
        conflict = f"barrier code {values['code']} already exists on bridge {bridge_id}"
        return store.create_unique("barriers", values, actor, "barrier", conflict=conflict)


def record_impact(
    store: Store,
    *,
    actor: str,
    barrier_id: int,
    struck_on: str,
    damaged_length_m: float,
    reported_by: str,
) -> dict[str, Any]:
    values: dict[str, Any] = {
        "barrier_id": barrier_id,
        "struck_on": parse_date(struck_on, "struck_on").isoformat(),
        "damaged_length_m": require_positive(damaged_length_m, "damaged_length_m"),
        "repaired_on": None,
        "reported_by": require_text(reported_by, "reported_by"),
    }
    with store.transaction():
        barrier = store.require_row("barriers", barrier_id)
        if values["damaged_length_m"] > float(barrier["length_m"]):
            raise ValidationError("damaged length exceeds the barrier length")
        detail = f"barrier {barrier_id} struck, {values['damaged_length_m']:g} m damaged"
        return store.create_row("barrier_impacts", values, actor, "barrier", detail, "impact")


def repair_impact(store: Store, *, actor: str, impact_id: int, repaired_on: str) -> dict[str, Any]:
    repaired = parse_date(repaired_on, "repaired_on")
    with store.transaction():
        impact = store.require_row("barrier_impacts", impact_id)
        if impact["repaired_on"] is not None:
            raise ValidationError("impact is already repaired")
        if repaired < parse_date(str(impact["struck_on"]), "struck_on"):
            raise ValidationError("repaired_on must not be before struck_on")
        return store.update_row(
            "barrier_impacts",
            impact_id,
            {"repaired_on": repaired.isoformat()},
            actor,
            "barrier",
            f"impact {impact_id} repaired",
            "repair",
        )


def list_barriers(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id)
    return store.rows("barriers", "code", "bridge_id = ?", (bridge_id,))


def required_containment(trucks_per_day: float) -> str:
    """Containment class the traffic exposure calls for.

    Heavy-vehicle flow is the driver: below 500 trucks a day normal
    containment suffices; above 5000 the bridge needs H2 or better.
    """
    if trucks_per_day >= 5000:
        return "H2"
    if trucks_per_day >= 2000:
        return "H1"
    if trucks_per_day >= 500:
        return "N2"
    return "N1"
