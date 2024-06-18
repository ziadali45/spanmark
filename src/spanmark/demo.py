"""Seed a small demonstration network through the domain creators.

Seeding goes through the same validation as real data, so the demo
can never contain records the CLI would refuse. Refuses to run on a
database that already has bridges.
"""

from __future__ import annotations

from typing import Any

from spanmark import (
    bearings,
    bridges,
    budgets,
    coatings,
    contractors,
    defects,
    drainage,
    inspections,
    joints,
    ratings,
    structure,
    traffic,
)
from spanmark.errors import ValidationError
from spanmark.store import Store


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
        joint = joints.register_joint(
            store,
            actor=actor,
            bridge_id=river_id,
            code="J-DEMO-1",
            location="west abutment",
            joint_type="strip_seal",
            movement_capacity_mm=80.0,
            installed_on="2015-06-01",
            condition=7,
        )
        joints.record_reading(
            store,
            actor=actor,
            joint_id=int(joint["id"]),
            measured_on="2026-01-20",
            gap_mm=42.0,
            temperature_c=8.0,
            measured_by="demo-inspector",
        )
        bearing = bearings.register_bearing(
            store,
            actor=actor,
            bridge_id=river_id,
            code="B-DEMO-1",
            location="pier 1",
            bearing_type="pot",
            installed_on="2005-04-01",
            design_life_years=30,
            vertical_capacity_kn=6500.0,
            condition=6,
        )
        bearings.record_offset(
            store,
            actor=actor,
            bearing_id=int(bearing["id"]),
            measured_on="2026-01-20",
            offset_mm=9.0,
            rotation_mrad=1.5,
            measured_by="demo-inspector",
        )
        coating = coatings.register_coating(
            store,
            actor=actor,
            bridge_id=river_id,
            code="C-DEMO-1",
            zone="girder webs",
            system="zinc_rich_epoxy",
            applied_on="2012-09-01",
            expected_life_years=20,
            area_m2=840.0,
            dry_film_um=240,
            condition=6,
        )
        coatings.record_breakdown(
            store,
            actor=actor,
            coating_id=int(coating["id"]),
            measured_on="2026-01-20",
            breakdown_pct=2.5,
            measured_by="demo-inspector",
        )
        gully = drainage.register_drainage(
            store,
            actor=actor,
            bridge_id=river_id,
            code="D-DEMO-1",
            kind="gully",
            location="deck chainage 30",
            catchment_m2=420.0,
            runoff_coefficient=0.9,
            capacity_l_s=9.0,
            installed_on="2015-06-01",
            condition=7,
        )
        drainage.record_blockage(
            store,
            actor=actor,
            drainage_id=int(gully["id"]),
            measured_on="2026-01-20",
            blockage_pct=15.0,
            measured_by="demo-inspector",
        )
    created["seeded"] = True
    return created
