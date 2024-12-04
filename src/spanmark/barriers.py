"""Safety barriers: parapets and guardrails with impact records.

A barrier is only as good as its containment class and its current
state. Impact damage left unrepaired is a gap in the containment
line, so unrepaired damaged length is tracked per barrier and the
required containment is checked against the traffic the bridge
actually carries.
"""

from __future__ import annotations

from typing import Any

from spanmark import traffic
from spanmark.errors import ValidationError
from spanmark.registers import attention_summary, component_values, transition_component
from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    parse_date,
    require_choice,
    require_finite_range,
    require_positive,
    require_text,
    utilisation_state,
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
    values = component_values(
        bridge_id,
        code,
        condition,
        None,
        installed_on,
        side=require_choice(side, "side", SIDES),
        barrier_type=require_choice(barrier_type, "barrier_type", BARRIER_TYPES),
        containment=require_choice(containment, "containment", CONTAINMENT),
        length_m=require_positive(length_m, "length_m"),
        height_m=require_positive(height_m, "height_m", max_value=3.0),
    )
    return store.create_on_bridge("barriers", values, actor, "barrier", label="barrier")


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
    return store.rows_on_bridge("barriers", bridge_id)


def transition_barrier(store: Store, *, actor: str, barrier_id: int, status: str) -> dict[str, Any]:
    """Retire a barrier as replaced or removed; it cannot return.

    A retired barrier leaves the containment attention list; open
    impact records stay on its history for audit, and the successor
    barrier is registered with its own containment class.
    """
    return transition_component(store, "barriers", barrier_id, actor, status, "barrier")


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


def barrier_assessment(store: Store, barrier_id: int) -> dict[str, Any]:
    barrier = store.require_row("barriers", barrier_id)
    damage = store.fetch_one(
        """
        SELECT COALESCE(SUM(damaged_length_m), 0) AS unrepaired_m,
               COUNT(*) AS open_impacts
        FROM barrier_impacts
        WHERE barrier_id = ? AND repaired_on IS NULL
        """,
        (barrier_id,),
    )
    unrepaired = float(damage["unrepaired_m"]) if damage else 0.0
    exposure = traffic.exposure(store, int(barrier["bridge_id"]))
    trucks = exposure.get("trucks_per_day")
    required = required_containment(float(trucks)) if trucks is not None else None
    provided_rank = CONTAINMENT_RANK[str(barrier["containment"])]
    state = first_failure_state(
        (unrepaired > 0, "damaged"),
        (required is not None and provided_rank < CONTAINMENT_RANK[required], "under_contained"),
        (required is None, "unknown_exposure"),
        ok_state="adequate",
    )
    return {
        "barrier_id": barrier["id"],
        "bridge_id": barrier["bridge_id"],
        "code": barrier["code"],
        "side": barrier["side"],
        "state": state,
        "containment": barrier["containment"],
        "required_containment": required,
        "trucks_per_day": trucks,
        "unrepaired_m": unrepaired,
        "open_impacts": int(damage["open_impacts"]) if damage else 0,
        "length_m": barrier["length_m"],
    }


def barrier_attention(store: Store) -> dict[str, Any]:
    """Barriers damaged or under-contained for their traffic.

    One grouped query totals unrepaired damage per barrier; traffic
    exposure is read once per affected bridge.
    """
    rows = store.fetch_all(
        """
        SELECT b.*, COALESCE(SUM(i.damaged_length_m), 0) AS unrepaired_m,
               COUNT(i.id) AS open_impacts
        FROM barriers b
        LEFT JOIN barrier_impacts i
            ON i.barrier_id = b.id AND i.repaired_on IS NULL
        WHERE b.status = 'in_service'
        GROUP BY b.id
        ORDER BY b.bridge_id, b.code
        """
    )
    exposure_by_bridge: dict[int, Any] = {}
    items: list[dict[str, Any]] = []
    for row in rows:
        bridge_id = int(row["bridge_id"])
        if bridge_id not in exposure_by_bridge:
            exposure_by_bridge[bridge_id] = traffic.exposure(store, bridge_id).get("trucks_per_day")
        trucks = exposure_by_bridge[bridge_id]
        required = required_containment(float(trucks)) if trucks is not None else None
        unrepaired = float(row["unrepaired_m"])
        under = (
            required is not None
            and CONTAINMENT_RANK[str(row["containment"])] < (CONTAINMENT_RANK[required])
        )
        if unrepaired > 0 or under:
            items.append(
                {
                    "barrier_id": row["id"],
                    "bridge_id": bridge_id,
                    "code": row["code"],
                    "state": "damaged" if unrepaired > 0 else "under_contained",
                    "containment": row["containment"],
                    "required_containment": required,
                    "unrepaired_m": unrepaired,
                    "open_impacts": int(row["open_impacts"]),
                }
            )
    return attention_summary("barriers_checked", rows, items)


# Working width class limits, metres of dynamic deflection
# plus vehicle intrusion behind the barrier face.
WORKING_WIDTH_CLASSES_M = {
    "W1": 0.6,
    "W2": 0.8,
    "W3": 1.0,
    "W4": 1.3,
    "W5": 1.7,
    "W6": 2.1,
    "W7": 2.5,
    "W8": 3.5,
}


def working_width_assessment(
    *,
    working_width_class: str,
    clearance_behind_m: float,
) -> dict[str, Any]:
    """Screen barrier working width against clearance behind it.

    A barrier that deflects into the pier, sign, or drop it
    protects has moved the hazard, not removed it; the class
    width must fit the space actually available.
    """
    require_choice(working_width_class, "working_width_class", WORKING_WIDTH_CLASSES_M)
    clearance = require_finite_range(clearance_behind_m, "clearance_behind_m", 0.0, 50.0)
    width = WORKING_WIDTH_CLASSES_M[working_width_class]
    ratio = width / clearance if clearance else float("inf")
    state = utilisation_state(ratio, over_state="working_width_exceeds_clearance")
    return {
        "working_width_class": working_width_class,
        "working_width_m": width,
        "clearance_behind_m": clearance,
        "state": state,
    }
