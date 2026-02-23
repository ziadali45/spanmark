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


def test_carrier_pipe_capacity_and_blockage() -> None:
    # 300 mm concrete at 1%: Manning velocity 1.368 m/s,
    # full capacity 96.7 l/s; 20% blockage leaves 77.4.
    result = drainage.carrier_pipe_assessment(
        pipe_material="concrete",
        diameter_mm=300.0,
        gradient_pct=1.0,
        blockage_pct=20.0,
        design_flow_l_s=60.0,
    )
    assert result["velocity_m_s"] == 1.368
    assert result["clear_capacity_l_s"] == pytest.approx(77.4, abs=0.2)
    assert result["state"] == "carrier_pipe_adequate"
    blocked = drainage.carrier_pipe_assessment(
        pipe_material="concrete",
        diameter_mm=300.0,
        gradient_pct=1.0,
        blockage_pct=55.0,
        design_flow_l_s=80.0,
    )
    assert blocked["state"] == "carrier_pipe_blocked_clean_first"
    flat = drainage.carrier_pipe_assessment(
        pipe_material="pvc",
        diameter_mm=150.0,
        gradient_pct=0.05,
        blockage_pct=0.0,
        design_flow_l_s=2.0,
    )
    assert flat["state"] == "silting_velocity"
    unknown = drainage.carrier_pipe_assessment(
        pipe_material="lead",
        diameter_mm=300.0,
        gradient_pct=1.0,
        blockage_pct=0.0,
        design_flow_l_s=10.0,
    )
    assert unknown["state"] == "pipe_material_unknown_cast_iron_assumed"


def test_ponding_spread_between_gullies() -> None:
    # 36 mm/h over 10 m width and 20 m spacing on concrete
    # (0.95 runoff) is 36*200*0.95/3,600 = 1.9 litres/s.
    clear = drainage.ponding_spread_assessment(
        deck_surface="concrete",
        rainfall_mm_per_hour=36.0,
        deck_width_m=10.0,
        crossfall_pct=2.5,
        gully_spacing_m=20.0,
        gully_capacity_litres_s=10.0,
        blockage_pct=0.0,
    )
    assert clear["flow_per_gully_litres_s"] == 1.9
    assert clear["utilisation"] == 0.19
    assert clear["state"] == "deck_drains_clear"
    flat = drainage.ponding_spread_assessment(
        deck_surface="concrete",
        rainfall_mm_per_hour=36.0,
        deck_width_m=10.0,
        crossfall_pct=0.2,
        gully_spacing_m=20.0,
        gully_capacity_litres_s=10.0,
        blockage_pct=0.0,
    )
    assert flat["state"] == "crossfall_too_flat_to_drain"
    overwhelmed = drainage.ponding_spread_assessment(
        deck_surface="steel_plate",
        rainfall_mm_per_hour=100.0,
        deck_width_m=10.0,
        crossfall_pct=2.5,
        gully_spacing_m=50.0,
        gully_capacity_litres_s=10.0,
        blockage_pct=50.0,
    )
    assert overwhelmed["flow_per_gully_litres_s"] == pytest.approx(13.889, abs=0.01)
    assert overwhelmed["effective_capacity_litres_s"] == 5.0
    assert overwhelmed["state"] == "gully_capacity_exceeded"
    unknown = drainage.ponding_spread_assessment(
        deck_surface="gravel",
        rainfall_mm_per_hour=10.0,
        deck_width_m=10.0,
        crossfall_pct=2.5,
        gully_spacing_m=20.0,
        gully_capacity_litres_s=10.0,
        blockage_pct=0.0,
    )
    assert unknown["state"] == "deck_surface_unknown_concrete_assumed"
