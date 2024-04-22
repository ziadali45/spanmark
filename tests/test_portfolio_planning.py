from __future__ import annotations

import pytest

from spanmark import bridges, budgets, closures, planning, portfolio
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_span


def _second_bridge(store: Store) -> dict:
    return bridges.create_bridge(
        store,
        actor=ACTOR,
        code="BR-002",
        name="Old Arch",
        route="R9",
        crossing="Creek",
        year_built=1930,
        length_m=40.0,
        width_m=7.0,
        lanes=1,
        owner="Town",
    )


def test_portfolio_slices(store: Store) -> None:
    first = make_bridge(store)
    second = _second_bridge(store)
    make_span(store, first["id"])
    owners = portfolio.by_owner(store)
    assert {row["owner"] for row in owners} == {"County", "Town"}
    routes = portfolio.by_route(store)
    assert routes[0]["route"] == "R9"
    assert routes[0]["bridges"] == 2
    assert routes[0]["total_length_m"] == 160.0
    ages = portfolio.age_bands(store, as_of="2026-01-01")
    bands = {row["band"] for row in ages}
    assert bands == {"25_to_49", "75_plus"}
    materials = portfolio.by_material(store)
    assert materials[0]["material"] == "steel"
    assert portfolio.oldest_bridges(store)[0]["code"] == "BR-002"
    assert portfolio.longest_bridges(store)[0]["code"] == "BR-001"
    assert second["year_built"] == 1930


def test_budget_burn_ratio(store: Store) -> None:
    budgets.create_budget(
        store,
        actor=ACTOR,
        fiscal_year=2026,
        category="inspection",
        allocated_cents=1_000_000,
    )
    rows = planning.budget_burn(store, fiscal_year=2026, as_of="2026-07-02")
    # Day 183 of 365 is 50.14% elapsed; nothing spent, burn 0.
    assert rows[0]["elapsed_pct"] == 50.14
    assert rows[0]["burn_ratio"] == 0.0
    assert rows[0]["over_pace"] is False
    with pytest.raises(ValidationError):
        planning.budget_burn(store, fiscal_year=2026, as_of="2027-01-01")


def test_closure_calendar_and_route_days(store: Store) -> None:
    bridge = make_bridge(store)
    closures.plan_closure(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="lane",
        starts_on="2026-04-01",
        ends_on="2026-04-10",
        reason="Survey",
    )
    calendar = planning.closure_calendar(store, starts_on="2026-04-05", ends_on="2026-04-30")
    assert len(calendar) == 1
    assert calendar[0]["days"] == 10
    route_days = planning.route_closure_days(store, starts_on="2026-04-05", ends_on="2026-04-30")
    # Clipped to the window: Apr 5..10 inclusive is 6 days.
    assert route_days[0]["closure_days"] == 6
    assert planning.closure_calendar(store, starts_on="2026-05-01", ends_on="2026-05-31") == []


def test_due_digest_empty_network(store: Store) -> None:
    make_bridge(store)
    digest = planning.due_digest(store, as_of="2026-03-01", horizon_days=90)
    assert digest["attention_count"] == 0
    assert digest["overdue_inspections"] == []
    with pytest.raises(ValidationError):
        planning.due_digest(store, as_of="2026-03-01", horizon_days=9999)
