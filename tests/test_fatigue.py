"""Fatigue details: S-N life, Miner damage, crack growth."""

from __future__ import annotations

import pytest

from spanmark import fatigue
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _detail(
    store: Store,
    bridge_id: int,
    code: str = "F1",
    category: str = "E_prime",
    stress: float = 39.0,
    cycles: int = 1000,
) -> int:
    row = fatigue.register_detail(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        location="girder flange splice",
        detail_category=category,
        stress_range_mpa=stress,
        cycles_per_year=cycles,
        critical_crack_mm=50.0,
        installed_on="2020-01-01",
        condition=6,
    )
    return int(row["id"])


def _crack(store: Store, detail_id: int, on: str, length: float) -> None:
    fatigue.record_crack(
        store,
        actor=ACTOR,
        detail_id=detail_id,
        measured_on=on,
        crack_length_mm=length,
        measured_by="sam",
    )


def test_allowable_cycles_sn_curve_and_fatigue_limit() -> None:
    # E_prime: A = 3.9e8, limit 18 MPa. At 39 MPa, N = 3.9e8 / 39^3.
    assert fatigue.allowable_cycles("E_prime", 39.0) == pytest.approx(6574.6, abs=0.1)
    assert fatigue.allowable_cycles("E_prime", 18.0) is None
    assert fatigue.allowable_cycles("A", 100.0) is None
    assert fatigue.allowable_cycles("A", 200.0) == pytest.approx(3125.0)


def test_remaining_life_and_damage_fraction(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    detail_id = _detail(store, bridge_id)
    assessed = fatigue.detail_assessment(store, detail_id, as_of="2026-01-01")
    assert assessed["allowable_cycles"] == 6575
    assert assessed["age_years"] == pytest.approx(6.0, abs=0.01)
    assert assessed["damage_fraction"] == pytest.approx(0.9126, abs=0.001)
    assert assessed["remaining_life_years"] == pytest.approx(0.57, abs=0.01)
    assert assessed["state"] == "retrofit_due"


def test_below_fatigue_limit_has_no_remaining_life_clock(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    detail_id = _detail(store, bridge_id, category="A", stress=100.0)
    assessed = fatigue.detail_assessment(store, detail_id, as_of="2026-01-01")
    assert assessed["state"] == "below_fatigue_limit"
    assert assessed["allowable_cycles"] is None
    assert assessed["remaining_life_years"] is None
    assert assessed["damage_fraction"] == 0.0


def test_crack_growth_projects_years_to_critical(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    detail_id = _detail(store, bridge_id, category="A", stress=100.0)
    _crack(store, detail_id, "2024-01-01", 10.0)
    _crack(store, detail_id, "2025-01-01", 20.0)
    _crack(store, detail_id, "2026-01-01", 30.0)
    assessed = fatigue.detail_assessment(store, detail_id, as_of="2026-01-01")
    assert assessed["crack_growth_mm_per_year"] == pytest.approx(10.0, abs=0.05)
    assert assessed["years_to_critical_crack"] == pytest.approx(2.0, abs=0.05)
    assert assessed["state"] == "crack_growing"


def test_critical_crack_is_life_exhausted(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    detail_id = _detail(store, bridge_id, category="A", stress=100.0)
    _crack(store, detail_id, "2026-01-01", 50.0)
    assessed = fatigue.detail_assessment(store, detail_id, as_of="2026-01-01")
    assert assessed["state"] == "life_exhausted"
    assert assessed["years_to_critical_crack"] == 0.0


def test_attention_ranks_shortest_fuse_first(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    slow = _detail(store, bridge_id, code="F1", cycles=700)
    fast = _detail(store, bridge_id, code="F2", cycles=1000)
    _detail(store, bridge_id, code="F3", category="A", stress=100.0)
    attention = fatigue.fatigue_attention(store, as_of="2026-01-01")
    assert attention["details_checked"] == 3
    assert [row["detail_id"] for row in attention["items"]] == [fast, slow]


def test_duplicate_code_bad_category_and_retirement(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    detail_id = _detail(store, bridge_id)
    with pytest.raises(ConflictError, match="fatigue detail code F1 already exists"):
        _detail(store, bridge_id)
    with pytest.raises(ValidationError, match="detail_category must be one of"):
        _detail(store, bridge_id, code="F2", category="Z")
    fatigue.transition_detail(store, actor=ACTOR, detail_id=detail_id, status="replaced")
    assert fatigue.fatigue_attention(store, as_of="2026-01-01")["details_checked"] == 0
    with pytest.raises(ValidationError, match="fatigue detail is replaced, not in service"):
        _crack(store, detail_id, "2026-01-02", 5.0)
    assert [row["code"] for row in fatigue.list_details(store, bridge_id)] == ["F1"]


def test_miner_damage_spectrum() -> None:
    # Category D: A=22e8, limit 48. At 100 MPa allowable is
    # 22e8/1e6 = 2200 cycles; 110 cycles a year is 0.05 damage.
    # The 40 MPa band is below the limit and does no damage.
    result = fatigue.miner_damage("D", [(100.0, 110.0), (40.0, 1_000_000.0)])
    assert result["damage_per_year"] == pytest.approx(0.05)
    assert result["remaining_life_years"] == pytest.approx(20.0)
    assert result["bands"][1]["allowable_cycles"] is None
    with pytest.raises(ValidationError, match="spectrum must be between 1 and 1000"):
        fatigue.miner_damage("D", [])


def test_paris_crack_growth() -> None:
    intensity = fatigue.stress_intensity_mpa_sqrt_m(stress_range_mpa=100.0, crack_length_mm=10.0)
    # 1.12 * 100 * sqrt(pi * 0.01) = 19.85.
    assert intensity == pytest.approx(19.85, abs=0.05)
    growth = fatigue.crack_growth_mm_per_year(
        stress_range_mpa=100.0, crack_length_mm=10.0, cycles_per_year=100_000.0
    )
    assert growth == pytest.approx(2.35, abs=0.1)
