from __future__ import annotations

from spanmark import bearings, coatings, components, joints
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
    return bridge_id


def test_component_attention_groups_by_bridge(store: Store) -> None:
    bridge_id = _seed(store)
    result = components.component_attention(store, as_of="2026-01-01")
    assert result["joints_needing_attention"] == 1
    assert result["bearings_urgent"] == 1
    assert result["coatings_urgent"] == 1
    assert result["bridges_affected"] == 1
    assert result["bridges"] == [
        {"bridge_id": bridge_id, "joints": 1, "bearings": 1, "coatings": 1, "total": 3}
    ]


def test_renewal_cashflow_combines_registers(store: Store) -> None:
    _seed(store)
    result = components.renewal_cashflow(store, as_of="2026-01-01", horizon_years=10)
    assert result["bearings_due"] == 1
    assert result["zones_due"] == 1
    assert result["total_cents"] == 3_400_000 + 250 * 9_800
    assert result["by_year"] == {
        "2025": {
            "bearings_cents": 3_400_000,
            "coatings_cents": 250 * 9_800,
            "total_cents": 3_400_000 + 250 * 9_800,
        }
    }
