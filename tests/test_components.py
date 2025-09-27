from __future__ import annotations

from spanmark import (
    barriers,
    bearings,
    cables,
    cathodic,
    coatings,
    components,
    drainage,
    joints,
    seismic,
    settlement,
    surfacing,
    tendons,
)
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _seed(store: Store) -> int:
    bridge = make_bridge(store)
    bridge_id = int(bridge["id"])
    joints.register_joint(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="J-1",
        location="abutment A",
        joint_type="modular",
        movement_capacity_mm=80.0,
        installed_on="2015-01-01",
        condition=5,
    )
    bearings.register_bearing(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="B-1",
        location="pier 2",
        bearing_type="pot",
        installed_on="2000-06-15",
        design_life_years=25,
        vertical_capacity_kn=4500.0,
        condition=4,
    )
    coatings.register_coating(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="C-1",
        zone="girder webs",
        system="zinc_rich_epoxy",
        applied_on="2010-03-01",
        expected_life_years=15,
        area_m2=250.0,
        dry_film_um=240,
        condition=4,
    )
    cable = cables.register_cable(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="S-1",
        plane="double_edge",
        anchor_location="deck chainage 42",
        strand_count=37,
        design_tension_kn=2000.0,
        installed_on="2010-05-01",
        condition=6,
    )
    cables.record_tension(
        store,
        actor=ACTOR,
        cable_id=int(cable["id"]),
        measured_on="2025-12-01",
        tension_kn=2600.0,
        broken_wires=0,
        measured_by="sam",
    )
    drainage.register_drainage(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="D-1",
        kind="gully",
        location="deck",
        catchment_m2=500.0,
        runoff_coefficient=0.9,
        capacity_l_s=1.0,
        installed_on="2010-01-01",
        condition=3,
    )
    barrier = barriers.register_barrier(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="P-1",
        side="north",
        barrier_type="steel_beam",
        containment="N1",
        length_m=100.0,
        height_m=0.6,
        installed_on="2010-01-01",
        condition=5,
    )
    barriers.record_impact(
        store,
        actor=ACTOR,
        barrier_id=int(barrier["id"]),
        struck_on="2025-12-15",
        damaged_length_m=10.0,
        reported_by="sam",
    )
    system = cathodic.register_system(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="CP-1",
        zone="pier 2 splash zone",
        system_type="galvanic",
        protected_area_m2=340.0,
        design_current_a=6.5,
        anode_life_years=20,
        installed_on="2020-06-01",
        condition=7,
    )
    cathodic.record_potential(
        store,
        actor=ACTOR,
        system_id=int(system["id"]),
        measured_on="2025-12-01",
        potential_mv=-700.0,
        current_a=3.4,
        measured_by="sam",
    )
    device = seismic.register_device(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="SD-1",
        location="pier 2 bearing line",
        device_type="viscous_damper",
        design_displacement_mm=250.0,
        force_capacity_kn=1800.0,
        gap_mm=20.0,
        installed_on="2019-05-01",
        condition=8,
    )
    seismic.record_movement(
        store,
        actor=ACTOR,
        device_id=int(device["id"]),
        measured_on="2025-12-01",
        displacement_mm=225.0,
        force_kn=1200.0,
        measured_by="sam",
    )
    tendon = tendons.register_tendon(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="T-1",
        location="girder 1 web",
        duct_type="corrugated_steel",
        strand_count=12,
        strand_area_mm2=150.0,
        ultimate_strength_mpa=1860.0,
        jacking_force_kn=2400.0,
        length_m=58.0,
        grouted_on="2008-06-01",
        condition=6,
    )
    tendons.record_lift_off(
        store,
        actor=ACTOR,
        tendon_id=int(tendon["id"]),
        measured_on="2025-12-01",
        lift_off_force_kn=2100.0,
        broken_strands=2,
        grout_void_pct=3.0,
        measured_by="sam",
    )
    point = settlement.register_point(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="S-1",
        support="pier 2",
        support_type="pier",
        baseline_elevation_m=50.0,
        allowable_settlement_mm=50.0,
        span_to_adjacent_m=40.0,
        installed_on="2010-01-01",
        condition=6,
    )
    settlement.record_levelling(
        store,
        actor=ACTOR,
        point_id=int(point["id"]),
        measured_on="2025-12-01",
        elevation_m=49.940,
        tilt_mm_per_m=0.5,
        measured_by="sam",
    )
    layer = surfacing.register_layer(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="SF-1",
        location="northbound carriageway",
        surface_type="stone_mastic_asphalt",
        area_m2=2400.0,
        thickness_mm=40.0,
        design_life_years=15,
        required_skid=50.0,
        laid_on="2018-06-01",
        condition=6,
    )
    surfacing.record_survey(
        store,
        actor=ACTOR,
        layer_id=int(layer["id"]),
        measured_on="2025-12-01",
        skid_resistance=44.0,
        rut_depth_mm=9.0,
        delamination_pct=2.0,
        measured_by="sam",
    )
    return bridge_id


def test_component_attention_groups_by_bridge(store: Store) -> None:
    bridge_id = _seed(store)
    result = components.component_attention(store, as_of="2026-01-01")
    assert result["joints_needing_attention"] == 1
    assert result["bearings_urgent"] == 1
    assert result["coatings_urgent"] == 1
    assert result["cables_urgent"] == 1
    assert result["drainage_needing_attention"] == 1
    assert result["barriers_needing_attention"] == 1
    assert result["fatigue_needing_attention"] == 0
    assert result["cathodic_needing_attention"] == 1
    assert result["seismic_needing_attention"] == 1
    assert result["tendons_needing_attention"] == 1
    assert result["settlement_needing_attention"] == 1
    assert result["surfacing_needing_attention"] == 1
    assert result["fenders_needing_attention"] == 0
    assert result["anchors_needing_attention"] == 0
    assert result["sensors_needing_attention"] == 0
    assert result["lighting_needing_attention"] == 0
    assert result["dehumidification_needing_attention"] == 0
    assert result["access_needing_attention"] == 0
    assert result["bridges_affected"] == 1
    assert result["bridges"] == [
        {
            "bridge_id": bridge_id,
            "joints": 1,
            "bearings": 1,
            "coatings": 1,
            "cables": 1,
            "drainage": 1,
            "barriers": 1,
            "fatigue": 0,
            "cathodic": 1,
            "seismic": 1,
            "tendons": 1,
            "settlement": 1,
            "surfacing": 1,
            "fenders": 0,
            "anchors": 0,
            "sensors": 0,
            "lighting": 0,
            "dehumidification": 0,
            "access": 0,
            "machinery": 0,
            "navmarks": 0,
            "tide": 0,
            "pumps": 0,
            "generators": 0,
            "wim": 0,
            "signals": 0,
            "barrier_machines": 0,
            "total": 11,
        }
    ]


def test_renewal_cashflow_combines_registers(store: Store) -> None:
    _seed(store)
    result = components.renewal_cashflow(store, as_of="2026-01-01", horizon_years=10)
    assert result["bearings_due"] == 1
    assert result["zones_due"] == 1
    assert result["surfacing_due"] == 1
    assert result["lighting_due"] == 0
    assert result["dehumidification_due"] == 0
    assert result["cathodic_due"] == 0
    assert result["access_due"] == 0
    assert result["total_cents"] == 24_810_000
    assert result["by_year"]["2025"]["bearings_cents"] == 3_400_000
    assert result["by_year"]["2025"]["coatings_cents"] == 250 * 9_800
    assert sum(entry["total_cents"] for entry in result["by_year"].values()) == 24_810_000


def test_bridge_component_risk_weights_severity(store: Store) -> None:
    bridge_id = _seed(store)
    result = components.bridge_component_risk(store, as_of="2026-01-01")
    assert result["bridges_at_risk"] == 1
    entry = result["bridges"][0]
    assert entry["bridge_id"] == bridge_id
    assert entry["urgent_components"] >= 5
    assert entry["heaviest_weight"] >= 20
    assert result["total_risk_score"] == entry["risk_score"]
    assert entry["registers_affected"] == sorted(entry["registers_affected"])


def test_register_health_summary_ranks_registers(store: Store) -> None:
    _seed(store)
    result = components.register_health_summary(store, as_of="2026-01-01")
    assert result["registers_checked"] >= 20
    assert result["urgent_total"] == sum(row["urgent"] for row in result["registers"])
    assert result["urgent_total"] > 0
    assert result["worst_register"] == result["registers"][0]["register"]
    assert 0.0 < result["worst_share"] <= 1.0
    urgents = [row["urgent"] for row in result["registers"]]
    assert urgents == sorted(urgents, reverse=True)


def test_register_health_summary_quiet_fleet(store: Store) -> None:
    result = components.register_health_summary(store, as_of="2026-01-01")
    assert result["urgent_total"] == 0
    assert result["worst_register"] is None
    assert result["worst_share"] == 0.0
    assert result["concentrated"] is False


def test_register_breadth_half_unenrolled() -> None:
    result = components.register_breadth(
        registers_total=30,
        registers_populated=28,
        components_total=5000,
        bridges_with_any_component_share=0.4,
        median_components_per_bridge=12.0,
    )
    assert result["populated_register_share"] == 0.9333
    assert result["state"] == "half_the_network_unenrolled"
