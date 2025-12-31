from __future__ import annotations

import pytest

from spanmark import materials, scour
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def test_stock_movements_and_guard(store: Store) -> None:
    material = materials.create_material(
        store,
        actor=ACTOR,
        code="MAT-1",
        name="Bearing pads",
        unit="each",
        reorder_level=5.0,
        unit_cost_cents=12_000,
    )
    materials.move_material(
        store,
        actor=ACTOR,
        material_id=material["id"],
        quantity=20.0,
        moved_on="2026-01-05",
        note="Delivery",
    )
    materials.move_material(
        store,
        actor=ACTOR,
        material_id=material["id"],
        quantity=-8.0,
        moved_on="2026-02-01",
    )
    rows = materials.list_materials(store)
    assert rows[0]["stock"] == 12.0
    assert rows[0]["stock_value_cents"] == 144_000
    with pytest.raises(ValidationError, match="insufficient stock"):
        materials.move_material(
            store,
            actor=ACTOR,
            material_id=material["id"],
            quantity=-13.0,
            moved_on="2026-02-02",
        )
    assert materials.list_materials(store, low_only=True) == []
    value = materials.stock_value(store)
    assert value["value_cents"] == 144_000
    history = materials.material_history(store, material["id"])
    assert [row["quantity"] for row in history] == [20.0, -8.0]


def test_scour_trend_and_alerts(store: Store) -> None:
    bridge = make_bridge(store)
    scour.record_reading(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        pier_ref="P1",
        measured_on="2024-01-01",
        depth_m=0.8,
        method="sonar",
    )
    scour.record_reading(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        pier_ref="P1",
        measured_on="2026-01-01",
        depth_m=2.4,
        method="diver",
    )
    trend = scour.pier_trend(store, bridge["id"], "P1")
    assert trend["latest_depth_m"] == 2.4
    assert trend["alert"] is True
    assert trend["deepening_m_per_year"] == pytest.approx(0.8, abs=0.01)
    assert trend["rapid"] is True
    alerts = scour.scour_alerts(store)
    assert alerts[0]["bridge_code"] == "BR-001"
    assert alerts[0]["pier_ref"] == "P1"


def test_scour_validation_and_empty_trend(store: Store) -> None:
    bridge = make_bridge(store)
    assert scour.pier_trend(store, bridge["id"], "P9")["readings"] == 0
    with pytest.raises(ValidationError, match="depth_m"):
        scour.record_reading(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            pier_ref="P1",
            measured_on="2026-01-01",
            depth_m=-1.0,
            method="rod",
        )


def test_riprap_sizing_round_trip() -> None:
    size = scour.riprap_stone_size_m(velocity_m_s=3.0)
    # 2.25 * 9 / (2*9.81*1.65) = 0.626 m.
    assert size == pytest.approx(0.626, abs=0.005)
    assert scour.riprap_layer_thickness_m(velocity_m_s=3.0) == pytest.approx(2.0 * size)
    assert scour.critical_velocity_m_s(stone_size_m=size) == pytest.approx(3.0, abs=0.02)


def test_pier_scour_depth_csu() -> None:
    # Width 2 m, depth 4 m, velocity 3 m/s: about 3.7 m.
    depth = scour.pier_scour_depth_m(pier_width_m=2.0, flow_depth_m=4.0, velocity_m_s=3.0)
    assert depth == pytest.approx(3.7, abs=0.15)
    assert scour.pier_scour_depth_m(pier_width_m=2.0, flow_depth_m=4.0, velocity_m_s=0.0) == 0.0


def test_foundation_scour_margin() -> None:
    shallow = scour.foundation_scour_assessment(
        pier_width_m=2.0, flow_depth_m=4.0, velocity_m_s=3.0, foundation_depth_m=4.0
    )
    assert shallow["state"] == "scour_critical"
    deep = scour.foundation_scour_assessment(
        pier_width_m=2.0, flow_depth_m=4.0, velocity_m_s=3.0, foundation_depth_m=8.0
    )
    assert deep["state"] == "acceptable"


def test_riprap_apron_against_placed_work() -> None:
    # At 3 m/s required stone is about 0.63 m and layer 1.25 m;
    # launching apron on a 2 m pier must reach 4 m.
    sound = scour.riprap_apron_assessment(
        countermeasure_type="launching_apron",
        pier_width_m=2.0,
        apron_extent_m=5.0,
        placed_stone_size_m=0.8,
        design_velocity_m_s=3.0,
        stone_loss_pct=5.0,
        layer_thickness_m=1.6,
    )
    assert sound["required_extent_m"] == 4.0
    assert sound["required_stone_size_m"] == pytest.approx(0.63, abs=0.02)
    assert sound["state"] == "apron_countermeasure_sound"
    undersized = scour.riprap_apron_assessment(
        countermeasure_type="launching_apron",
        pier_width_m=2.0,
        apron_extent_m=5.0,
        placed_stone_size_m=0.3,
        design_velocity_m_s=3.0,
        stone_loss_pct=5.0,
        layer_thickness_m=1.6,
    )
    assert undersized["state"] == "stone_undersized_for_flood"
    short = scour.riprap_apron_assessment(
        countermeasure_type="launching_apron",
        pier_width_m=2.0,
        apron_extent_m=2.5,
        placed_stone_size_m=0.8,
        design_velocity_m_s=3.0,
        stone_loss_pct=5.0,
        layer_thickness_m=1.6,
    )
    assert short["state"] == "apron_too_short_to_launch"
    stripped = scour.riprap_apron_assessment(
        countermeasure_type="flat_apron",
        pier_width_m=2.0,
        apron_extent_m=4.0,
        placed_stone_size_m=0.8,
        design_velocity_m_s=3.0,
        stone_loss_pct=40.0,
        layer_thickness_m=1.6,
    )
    assert stripped["state"] == "stone_loss_exposes_bed"


def test_debris_raft_scour() -> None:
    # A lodged tree widens a 2 m pier by 2.2 to 4.4 m;
    # scour scales by 2.2**0.65, about 1.67, so 2 m of
    # clear-water scour becomes about 3.34 m.
    tree = scour.debris_raft_scour_assessment(
        raft_kind="lodged_tree",
        pier_width_m=2.0,
        flow_depth_m=4.0,
        velocity_m_s=2.0,
        clear_water_scour_m=2.0,
        foundation_depth_m=6.0,
        waterway_width_m=50.0,
    )
    assert tree["effective_pier_width_m"] == 4.4
    assert tree["raft_scour_m"] == pytest.approx(3.34, abs=0.05)
    assert tree["waterway_blockage_share"] == pytest.approx(0.088, abs=0.001)
    assert tree["state"] == "raft_scour_tolerable_monitor"
    jam = scour.debris_raft_scour_assessment(
        raft_kind="log_jam",
        pier_width_m=2.0,
        flow_depth_m=4.0,
        velocity_m_s=2.0,
        clear_water_scour_m=3.0,
        foundation_depth_m=5.0,
        waterway_width_m=50.0,
    )
    assert jam["raft_scour_m"] == pytest.approx(6.13, abs=0.1)
    assert jam["state"] == "raft_scour_reaches_foundation"
    blocked = scour.debris_raft_scour_assessment(
        raft_kind="branch_raft",
        pier_width_m=3.0,
        flow_depth_m=4.0,
        velocity_m_s=2.0,
        clear_water_scour_m=1.0,
        foundation_depth_m=8.0,
        waterway_width_m=15.0,
    )
    assert blocked["waterway_blockage_share"] == pytest.approx(0.32, abs=0.001)
    assert blocked["state"] == "waterway_blockage_afflux_risk"
    unknown = scour.debris_raft_scour_assessment(
        raft_kind="car",
        pier_width_m=2.0,
        flow_depth_m=4.0,
        velocity_m_s=2.0,
        clear_water_scour_m=1.0,
        foundation_depth_m=8.0,
        waterway_width_m=50.0,
    )
    assert unknown["state"] == "raft_kind_unknown_log_jam_assumed"
