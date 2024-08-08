"""Seed a small demonstration network through the domain creators.

Seeding goes through the same validation as real data, so the demo
can never contain records the CLI would refuse. Refuses to run on a
database that already has bridges.
"""

from __future__ import annotations

from typing import Any

from spanmark import (
    anchors,
    bridges,
    budgets,
    contractors,
    defects,
    demo_components,
    fenders,
    inspections,
    ratings,
    sensors,
    settlement,
    structure,
    surfacing,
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
        deck_codes = demo_components.seed_deck_components(store, actor, river_id)
        structural_codes = demo_components.seed_structural_components(store, actor, river_id)
        point = settlement.register_point(
            store,
            actor=actor,
            bridge_id=river_id,
            code="S-DEMO-1",
            support="pier 2",
            support_type="pier",
            baseline_elevation_m=50.0,
            allowable_settlement_mm=50.0,
            span_to_adjacent_m=40.0,
            installed_on="2010-01-01",
            condition=8,
        )
        settlement.record_levelling(
            store,
            actor=actor,
            point_id=int(point["id"]),
            measured_on="2026-01-20",
            elevation_m=49.985,
            tilt_mm_per_m=0.4,
            measured_by="demo-inspector",
        )
        layer = surfacing.register_layer(
            store,
            actor=actor,
            bridge_id=river_id,
            code="SF-DEMO-1",
            location="northbound carriageway",
            surface_type="stone_mastic_asphalt",
            area_m2=1320.0,
            thickness_mm=40.0,
            design_life_years=15,
            required_skid=50.0,
            laid_on="2018-06-01",
            condition=7,
        )
        surfacing.record_survey(
            store,
            actor=actor,
            layer_id=int(layer["id"]),
            measured_on="2026-01-20",
            skid_resistance=57.0,
            rut_depth_mm=7.0,
            delamination_pct=1.0,
            measured_by="demo-inspector",
        )
        fender = fenders.register_fender(
            store,
            actor=actor,
            bridge_id=river_id,
            code="FD-DEMO-1",
            location="pier 1 navigation face",
            fender_type="cone",
            rated_energy_kj=800.0,
            rated_reaction_kn=1200.0,
            rated_deflection_mm=1000.0,
            design_vessel_tonnes=20_000.0,
            installed_on="2016-04-01",
            condition=8,
        )
        fenders.record_deflection(
            store,
            actor=actor,
            fender_id=int(fender["id"]),
            measured_on="2026-01-20",
            deflection_mm=420.0,
            permanent_set_mm=25.0,
            panel_damage_pct=4.0,
            measured_by="demo-inspector",
        )
        anchor = anchors.register_anchor(
            store,
            actor=actor,
            bridge_id=river_id,
            code="GA-DEMO-1",
            location="west abutment wing wall",
            anchor_type="strand",
            design_load_kn=1000.0,
            lock_off_load_kn=800.0,
            free_length_m=12.0,
            bonded_length_m=8.0,
            installed_on="2014-09-01",
            condition=8,
        )
        anchors.record_lift_off(
            store,
            actor=actor,
            anchor_id=int(anchor["id"]),
            measured_on="2026-01-20",
            lift_off_load_kn=765.0,
            head_displacement_mm=7.0,
            corrosion_pct=2.0,
            measured_by="demo-inspector",
        )
        sensor = sensors.register_sensor(
            store,
            actor=actor,
            bridge_id=river_id,
            code="SHM-DEMO-1",
            location="midspan deck soffit",
            sensor_type="accelerometer",
            sampling_hz=100.0,
            calibration_interval_months=12,
            last_calibrated_on="2025-06-01",
            installed_on="2023-05-01",
            condition=8,
        )
        sensors.record_health(
            store,
            actor=actor,
            sensor_id=int(sensor["id"]),
            measured_on="2026-01-20",
            battery_pct=84.0,
            completeness_pct=98.5,
            drift_pct=1.1,
            measured_by="demo-inspector",
        )
        created["components"] = [
            *deck_codes,
            *structural_codes,
            point["code"],
            layer["code"],
            fender["code"],
            anchor["code"],
            sensor["code"],
        ]
    created["seeded"] = True
    return created
