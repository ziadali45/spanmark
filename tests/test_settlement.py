"""Settlement points: total movement, rate, distortion, tilt."""

from __future__ import annotations

import pytest

from spanmark import settlement
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _point(store: Store, bridge_id: int, code: str = "S1", span_m: float = 40.0) -> int:
    row = settlement.register_point(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        support="pier 2",
        support_type="pier",
        baseline_elevation_m=50.0,
        allowable_settlement_mm=50.0,
        span_to_adjacent_m=span_m,
        installed_on="2010-01-01",
        condition=8,
    )
    return int(row["id"])


def _level(store: Store, point_id: int, on: str, elevation: float, tilt: float = 0.5) -> None:
    settlement.record_levelling(
        store,
        actor=ACTOR,
        point_id=point_id,
        measured_on=on,
        elevation_m=elevation,
        tilt_mm_per_m=tilt,
        measured_by="sam",
    )


def test_unmeasured_point_reports_no_reading(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    assessed = settlement.point_assessment(store, _point(store, bridge_id))
    assert assessed["state"] == "no_reading"
    assert assessed["settlement_mm"] is None
    assert assessed["rate_mm_per_year"] is None


def test_stable_point_with_slow_movement(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    point_id = _point(store, bridge_id)
    _level(store, point_id, "2020-01-01", 49.990)
    _level(store, point_id, "2026-01-01", 49.980)
    assessed = settlement.point_assessment(store, point_id)
    assert assessed["state"] == "stable"
    assert assessed["settlement_mm"] == 20.0
    # 10 mm over six years is well under the rapid threshold.
    assert assessed["rate_mm_per_year"] == pytest.approx(1.67, abs=0.02)


def test_allowable_exceeded_and_distortion_states(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    sunk = _point(store, bridge_id, code="S1")
    _level(store, sunk, "2026-01-01", 49.940)
    assessed = settlement.point_assessment(store, sunk)
    assert assessed["state"] == "allowable_exceeded"
    assert assessed["settlement_mm"] == 60.0
    twisted = _point(store, bridge_id, code="S2", span_m=20.0)
    # 45 mm over a 20 m span is distortion past 1 in 500, inside
    # the 50 mm allowable, so distortion is the governing state.
    _level(store, twisted, "2026-01-01", 49.955)
    assessed = settlement.point_assessment(store, twisted)
    assert assessed["state"] == "distortion_alert"
    assert assessed["angular_distortion"] == pytest.approx(0.00225, abs=0.00001)


def test_rapid_settlement_and_tilting_states(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    rapid = _point(store, bridge_id, code="S1")
    _level(store, rapid, "2025-01-01", 49.990)
    _level(store, rapid, "2026-01-01", 49.975)
    assessed = settlement.point_assessment(store, rapid)
    assert assessed["state"] == "rapid_settlement"
    assert assessed["rate_mm_per_year"] == pytest.approx(15.0, abs=0.1)
    tilting = _point(store, bridge_id, code="S2")
    _level(store, tilting, "2026-01-01", 49.990, tilt=3.5)
    assert settlement.point_assessment(store, tilting)["state"] == "tilting"


def test_heaving_point_is_flagged(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    point_id = _point(store, bridge_id)
    _level(store, point_id, "2026-01-01", 50.025)
    assessed = settlement.point_assessment(store, point_id)
    assert assessed["state"] == "heaving"
    assert assessed["settlement_mm"] == -25.0


def test_attention_ranks_largest_movement_first(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    sunk = _point(store, bridge_id, code="S1")
    _level(store, sunk, "2026-01-01", 49.940)
    tilting = _point(store, bridge_id, code="S2")
    _level(store, tilting, "2026-01-01", 49.990, tilt=3.5)
    stable = _point(store, bridge_id, code="S3")
    _level(store, stable, "2026-01-01", 49.995)
    attention = settlement.settlement_attention(store)
    assert attention["points_checked"] == 3
    assert [row["point_id"] for row in attention["items"]] == [sunk, tilting]


def test_duplicate_code_bad_type_and_retirement(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    point_id = _point(store, bridge_id)
    with pytest.raises(ConflictError, match="settlement point code S1 already exists"):
        _point(store, bridge_id)
    with pytest.raises(ValidationError, match="support_type must be one of"):
        settlement.register_point(
            store,
            actor=ACTOR,
            bridge_id=bridge_id,
            code="S2",
            support="pier 3",
            support_type="column",
            baseline_elevation_m=50.0,
            allowable_settlement_mm=50.0,
            span_to_adjacent_m=40.0,
            installed_on="2010-01-01",
            condition=8,
        )
    settlement.transition_point(store, actor=ACTOR, point_id=point_id, status="removed")
    assert settlement.settlement_attention(store)["points_checked"] == 0
    with pytest.raises(ValidationError, match="settlement point is removed, not in service"):
        _level(store, point_id, "2026-01-01", 49.990)
    with pytest.raises(ValidationError, match="settlement point is not in service"):
        settlement.point_assessment(store, point_id)
    assert [row["code"] for row in settlement.list_points(store, bridge_id)] == ["S1"]


def test_angular_distortion_scale() -> None:
    # 20 mm over 20 m is 1 in 1000: acceptable.
    mild = settlement.angular_distortion(differential_settlement_mm=20.0, span_to_adjacent_m=20.0)
    assert mild["one_in_n"] == 1000.0
    assert mild["state"] == "acceptable"
    # 100 mm over 20 m is 1 in 200: serviceability damage.
    worse = settlement.angular_distortion(
        differential_settlement_mm=-100.0, span_to_adjacent_m=20.0
    )
    assert worse["one_in_n"] == 200.0
    assert worse["state"] == "serviceability_damage"
    level = settlement.angular_distortion(differential_settlement_mm=0.0, span_to_adjacent_m=20.0)
    assert level["state"] == "level"
