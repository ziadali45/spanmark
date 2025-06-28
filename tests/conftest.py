from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from spanmark import bridges, structure
from spanmark.cli import main
from spanmark.store import Store

ACTOR = "alice"


def assess_with(base: dict[str, Any], function: Any) -> Any:
    """Assessment callable over one base case plus overrides.

    Screening tests state one acceptable base and vary a
    single input per failure state; the merge lives here
    so each test file states only its base values.
    """

    def assess(**overrides: Any) -> dict[str, Any]:
        return function(**{**base, **overrides})

    return assess


def run_cli_fields(db: Path, *argv: str, **fields: object) -> int:
    """Run the CLI with named inputs; flags are dashed field names."""
    flags: list[str] = []
    for field, value in fields.items():
        flags += ["--" + field.replace("_", "-"), str(value)]
    return main(["--db", str(db), "--actor", ACTOR, "--json", *argv, *flags])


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
