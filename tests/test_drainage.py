from __future__ import annotations

import pytest

from spanmark import drainage
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _asset(
    store: Store, bridge_id: int, code: str = "D-1", capacity_l_s: float = 12.0
) -> dict[str, object]:
    return drainage.register_drainage(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        kind="gully",
        location="deck low point",
        catchment_m2=720.0,
        runoff_coefficient=0.9,
        capacity_l_s=capacity_l_s,
        installed_on="2018-05-01",
        condition=7,
    )


def test_design_flow_rational_method() -> None:
    assert drainage.design_flow_l_s(720.0, 0.9) == 9.0
    assert drainage.design_flow_l_s(360.0, 1.0) == 5.0


def test_drainage_assessment_states(store: Store) -> None:
    bridge = make_bridge(store)
    adequate = _asset(store, int(bridge["id"]))
    result = drainage.drainage_assessment(store, int(adequate["id"]))
    assert result["state"] == "adequate"
    assert result["design_flow_l_s"] == 9.0
    assert result["headroom_l_s"] == 3.0

    drainage.record_blockage(
        store,
        actor=ACTOR,
        drainage_id=int(adequate["id"]),
        measured_on="2026-01-01",
        blockage_pct=50.0,
        measured_by="sam",
    )
    blocked = drainage.drainage_assessment(store, int(adequate["id"]))
    assert blocked["state"] == "blocked"
    assert blocked["effective_capacity_l_s"] == 6.0

    undersized = _asset(store, int(bridge["id"]), code="D-2", capacity_l_s=8.0)
    assert drainage.drainage_assessment(store, int(undersized["id"]))["state"] == "undersized"


def test_drainage_attention(store: Store) -> None:
    bridge = make_bridge(store)
    _asset(store, int(bridge["id"]), code="D-OK")
    _asset(store, int(bridge["id"]), code="D-SMALL", capacity_l_s=8.0)
    result = drainage.drainage_attention(store)
    assert result["assets_checked"] == 2
    assert result["needing_attention"] == 1
    assert result["items"][0]["code"] == "D-SMALL"


def test_drainage_validation_and_conflicts(store: Store) -> None:
    bridge = make_bridge(store)
    asset = _asset(store, int(bridge["id"]))
    with pytest.raises(ConflictError):
        _asset(store, int(bridge["id"]))
    with pytest.raises(ValidationError):
        drainage.record_blockage(
            store,
            actor=ACTOR,
            drainage_id=int(asset["id"]),
            measured_on="2026-01-01",
            blockage_pct=140.0,
            measured_by="sam",
        )
    assert [row["code"] for row in drainage.list_drainage(store, int(bridge["id"]))] == ["D-1"]


def test_grate_capacity_and_ponding_inverse() -> None:
    capacity = drainage.grate_capacity_l_s(grate_area_m2=0.1, ponding_depth_mm=25.0)
    # 0.6 * 0.1 * sqrt(2*9.81*0.025) m3/s = 42.03 l/s.
    assert capacity == pytest.approx(42.03, abs=0.05)
    depth = drainage.ponding_depth_mm(flow_l_s=capacity, grate_area_m2=0.1)
    assert depth == pytest.approx(25.0, abs=0.1)
    assert drainage.grate_capacity_l_s(grate_area_m2=0.1, ponding_depth_mm=0.0) == 0.0


def test_runoff_and_scupper_spacing() -> None:
    # 50 mm/h on 2000 m2 at 0.95: about 26.4 l/s.
    runoff = drainage.runoff_flow_l_s(rainfall_mm_per_hour=50.0, catchment_area_m2=2000.0)
    assert runoff == pytest.approx(26.39, abs=0.05)
    result = drainage.scupper_spacing_assessment(
        deck_length_m=200.0,
        deck_width_m=10.0,
        rainfall_mm_per_hour=50.0,
        scupper_capacity_l_s=10.0,
        scupper_count=4,
    )
    assert result["spacing_m"] == 50.0
    assert result["state"] == "acceptable"
