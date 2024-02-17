from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from spanmark import bridges, structure
from spanmark.store import Store

ACTOR = "alice"


@pytest.fixture()
def store() -> Iterator[Store]:
    instance = Store(":memory:")
    yield instance
    instance.close()


def make_bridge(store: Store, code: str = "BR-001", length_m: float = 120.0) -> dict[str, Any]:
    return bridges.create_bridge(
        store,
        actor=ACTOR,
        code=code,
        name="River Crossing",
        route="R9",
        crossing="River A",
        year_built=1985,
        length_m=length_m,
        width_m=11.0,
        lanes=2,
        owner="County",
    )


def make_span(store: Store, bridge_id: int, number: int = 1) -> dict[str, Any]:
    return structure.add_span(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        number=number,
        length_m=60.0,
        structure_type="beam",
        material="steel",
        clearance_m=5.5,
    )


def make_element(store: Store, span_id: int) -> dict[str, Any]:
    return structure.add_element(
        store,
        actor=ACTOR,
        span_id=span_id,
        kind="deck",
        quantity=100.0,
        unit="m2",
        cs1=70.0,
        cs2=20.0,
        cs3=8.0,
        cs4=2.0,
    )
