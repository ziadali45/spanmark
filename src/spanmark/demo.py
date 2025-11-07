"""Seed a small demonstration network through the domain creators.

Seeding goes through the same validation as real data, so the demo
can never contain records the CLI would refuse. Refuses to run on a
database that already has bridges.
"""

from __future__ import annotations

from typing import Any

from spanmark import (
    bridges,
    budgets,
    contractors,
    defects,
    demo_components,
    inspections,
    ratings,
    structure,
    traffic,
)
from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import require_finite_range, require_int_range, state_result


def seed_demo(store: Store, *, actor: str) -> dict[str, Any]:
    existing = store.fetch_one("SELECT COUNT(*) AS n FROM bridges")
    if existing is not None and int(existing["n"]) > 0:
        raise ValidationError("demo seed requires an empty bridge register")
    created: dict[str, Any] = {"bridges": []}
    with store.transaction():
        river = bridges.create_bridge(
            store,
            actor=actor,
            code="DEMO-001",
            name="River Crossing",
            route="R9",
            crossing="River A",
            year_built=1985,
            length_m=120.0,
            width_m=11.0,
            lanes=2,
            owner="County",
        )
        arch = bridges.create_bridge(
            store,
            actor=actor,
            code="DEMO-002",
            name="Old Arch",
            route="R4",
            crossing="Creek B",
            year_built=1932,
            length_m=40.0,
            width_m=7.0,
            lanes=1,
            owner="Town",
        )
        created["bridges"] = [river["code"], arch["code"]]
        span = structure.add_span(
            store,
            actor=actor,
            bridge_id=int(river["id"]),
            number=1,
            length_m=60.0,
            structure_type="beam",
            material="steel",
            clearance_m=5.5,
        )
        deck = structure.add_element(
            store,
            actor=actor,
            span_id=int(span["id"]),
            kind="deck",
            quantity=660.0,
            unit="m2",
            cs1=500.0,
            cs2=100.0,
            cs3=45.0,
            cs4=15.0,
        )
        inspection = inspections.schedule_inspection(
            store,
            actor=actor,
            bridge_id=int(river["id"]),
            kind="routine",
            inspector="demo-inspector",
            scheduled_on="2026-01-10",
            due_on="2026-02-10",
        )
        inspections.complete_inspection(
            store,
            actor=actor,
            inspection_id=int(inspection["id"]),
            completed_on="2026-01-20",
            condition=6,
            notes="Demo inspection",
        )
        defects.report_defect(
            store,
            actor=actor,
            element_id=int(deck["id"]),
            category="spall",
            severity=2,
            discovered_on="2026-01-20",
            description="Deck spalling near joint",
            estimated_cost_cents=850_000,
            inspection_id=int(inspection["id"]),
        )
        ratings.record_rating(
            store,
            actor=actor,
            bridge_id=int(river["id"]),
            method="lrfd",
            inventory_t=30.0,
            operating_t=40.0,
            posted_t=32.0,
            engineer="demo-engineer",
            effective_on="2026-01-01",
            expires_on="2031-01-01",
        )
        traffic.record_count(
            store,
            actor=actor,
            bridge_id=int(river["id"]),
            counted_on="2026-01-05",
            vehicles_per_day=9200,
            trucks_pct=14.0,
            method="automatic",
        )
        contractors.create_contractor(
            store,
            actor=actor,
            code="DEMO-CON",
            name="Demo Builders",
            licence="LIC-DEMO",
            insurance_expiry="2027-12-31",
        )
        budgets.create_budget(
            store,
            actor=actor,
            fiscal_year=2026,
            category="rehabilitation",
            allocated_cents=50_000_000,
        )
        river_id = int(river["id"])
        deck_codes = demo_components.seed_deck_components(store, actor, river_id)
        structural_codes = demo_components.seed_structural_components(store, actor, river_id)
        monitoring_codes = demo_components.seed_monitoring_components(store, actor, river_id)
        created["components"] = [*deck_codes, *structural_codes, *monitoring_codes]
    created["seeded"] = True
    return created


def demo_fidelity(
    *,
    bridges_seeded: int,
    registers_seeded_share: float,
    states_exercised_share: float,
    years_of_history: float,
    defects_open_share: float,
) -> dict[str, Any]:
    """Whether the demo network teaches the real system.

    A demonstration database that contains three pristine
    bridges teaches the menus and nothing else: every
    report comes back empty, every verdict reads
    acceptable, and the first real database — with its
    overdue inspections, its severe defects, its expired
    rating — looks like a malfunction rather than the
    normal condition the system was built for. Fidelity
    therefore measures coverage of the state space, not
    row counts: registers seeded, verdict states a user
    can actually reach by clicking, years of history for
    the trend views to draw, and a defect backlog with
    the shape of real neglect. A demo that cannot produce
    a red verdict cannot demonstrate the product, however
    clean its data.
    """
    seeded = require_int_range(bridges_seeded, "bridges_seeded", 0, 100_000)
    registers = require_finite_range(registers_seeded_share, "registers_seeded_share", 0.0, 1.0)
    states = require_finite_range(states_exercised_share, "states_exercised_share", 0.0, 1.0)
    history = require_finite_range(years_of_history, "years_of_history", 0.0, 100.0)
    backlog = require_finite_range(defects_open_share, "defects_open_share", 0.0, 1.0)
    score = 0.3 * registers + 0.35 * states + 0.2 * min(history / 5.0, 1.0) + 0.15 * backlog
    if states < 0.3:
        verdict = "demo_cannot_produce_a_red_verdict"
    elif score >= 0.8:
        verdict = "demo_teaches_the_real_system"
    elif score >= 0.55:
        verdict = "demo_usable_but_thin"
    else:
        verdict = "demo_is_a_menu_tour_only"
    return state_result(
        verdict,
        fidelity_score=round(score, 4),
        bridges_seeded=seeded,
        states_exercised_share=states,
    )


def seed_safety(
    *,
    existing_bridges: int,
    existing_mutations: int,
    demo_actor_share: float,
    days_since_seed: float,
    demo_rows_deleted_share: float,
) -> dict[str, Any]:
    """Whether demo data can be told apart from the real register.

    Seeded data that mixes with real records poisons
    every average it touches, and the poison is worst
    when the demo was realistic — the same fidelity
    that teaches the system also disguises its rows.
    The actor share states whether demo rows carry a
    distinguishable author; deletion share states
    whether cleanup actually happened; age states how
    long the contamination has had to spread into
    reports. A demo seeded into a register with real
    mutations and no distinguishing actor cannot be
    cleaned by deletion, only by restore, and the
    verdict should say so before someone tries.
    """
    bridges = require_finite_range(float(existing_bridges), "existing_bridges", 0.0, 1_000_000.0)
    mutations = require_finite_range(
        float(existing_mutations), "existing_mutations", 0.0, 100_000_000.0
    )
    actor_share = require_finite_range(demo_actor_share, "demo_actor_share", 0.0, 1.0)
    age = require_finite_range(days_since_seed, "days_since_seed", 0.0, 100_000.0)
    deleted = require_finite_range(demo_rows_deleted_share, "demo_rows_deleted_share", 0.0, 1.0)
    if mutations > 0 and actor_share < 0.9:
        verdict = "demo_mixed_with_real_data_restore_only"
    elif bridges > 0 and deleted < 1.0 and age >= 30.0:
        verdict = "demo_rows_lingering_in_reports"
    elif deleted >= 1.0:
        verdict = "demo_fully_removed"
    elif actor_share >= 0.99:
        verdict = "demo_rows_distinguishable_and_removable"
    else:
        verdict = "seed_safety_watch"
    return state_result(
        verdict,
        existing_bridges=int(bridges),
        demo_actor_share=actor_share,
        days_since_seed=age,
        demo_rows_deleted_share=deleted,
    )


def demo_coverage(
    *,
    workflows_total: int,
    workflows_exercised_by_demo: int,
    registers_seeded: int,
    registers_total: int,
    edge_cases_seeded: int,
) -> dict[str, Any]:
    """Whether the demo exercises the system or decorates it.

    Workflow coverage states what a new user can
    try; register coverage states what data shapes
    they will meet; edge cases state whether the
    demo teaches the hard paths or only the happy
    one.
    """
    workflows = require_finite_range(float(workflows_total), "workflows_total", 1.0, 100_000.0)
    exercised = require_finite_range(
        float(workflows_exercised_by_demo), "workflows_exercised_by_demo", 0.0, 100_000.0
    )
    seeded = require_finite_range(float(registers_seeded), "registers_seeded", 0.0, 100_000.0)
    registers = require_finite_range(float(registers_total), "registers_total", 1.0, 100_000.0)
    edge = require_finite_range(float(edge_cases_seeded), "edge_cases_seeded", 0.0, 100_000.0)
    workflow_share = exercised / workflows
    register_share = seeded / registers
    if workflow_share < 0.5:
        verdict = "demo_exercises_minority_of_workflows"
    elif edge == 0:
        verdict = "demo_happy_path_only"
    elif register_share < 0.5:
        verdict = "half_the_registers_empty_in_demo"
    elif workflow_share >= 0.9:
        verdict = "demo_covers_the_system"
    else:
        verdict = "demo_coverage_partial"
    return state_result(
        verdict,
        workflow_coverage_share=round(workflow_share, 4),
        register_coverage_share=round(register_share, 4),
        edge_cases_seeded=int(edge),
    )
