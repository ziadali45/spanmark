from __future__ import annotations

import pytest

from spanmark import bridges, structure
from spanmark.errors import StateError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_span


def test_span_lengths_cannot_exceed_bridge(store: Store) -> None:
    bridge = make_bridge(store)
    make_span(store, bridge["id"])
    with pytest.raises(ValidationError):
        structure.add_span(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            number=2,
            length_m=float(bridge["length_m"]),
            structure_type="beam",
            material="steel",
            clearance_m=5.0,
        )


def test_element_states_must_sum_to_quantity(store: Store) -> None:
    bridge = make_bridge(store)
    span = make_span(store, bridge["id"])
    with pytest.raises(ValidationError):
        structure.add_element(
            store,
            actor=ACTOR,
            span_id=span["id"],
            kind="deck",
            quantity=100.0,
            unit="m2",
            cs1=90.0,
            cs2=5.0,
            cs3=0.0,
            cs4=0.0,
        )
    element = structure.add_element(
        store,
        actor=ACTOR,
        span_id=span["id"],
        kind="deck",
        quantity=100.0,
        unit="m2",
        cs1=90.0,
        cs2=10.0,
        cs3=0.0,
        cs4=0.0,
    )
    updated = structure.update_element_condition(
        store,
        actor=ACTOR,
        element_id=element["id"],
        cs1=80.0,
        cs2=15.0,
        cs3=5.0,
        cs4=0.0,
    )
    assert updated["cs3"] == 5.0


def test_retired_bridge_is_terminal(store: Store) -> None:
    bridge = make_bridge(store)
    retired = bridges.set_bridge_status(
        store, actor=ACTOR, bridge_id=bridge["id"], status="retired"
    )
    assert retired["status"] == "retired"
    with pytest.raises(StateError):
        bridges.set_bridge_status(store, actor=ACTOR, bridge_id=bridge["id"], status="open")
