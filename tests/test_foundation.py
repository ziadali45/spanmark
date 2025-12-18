"""Foundation bearing and settlement screening."""

from __future__ import annotations

import pytest

from spanmark import foundation


def test_bearing_pressure_with_eccentricity() -> None:
    centred = foundation.bearing_pressure_kpa(
        vertical_load_kn=10000.0, footing_length_m=10.0, footing_width_m=5.0
    )
    assert centred == 200.0
    eccentric = foundation.bearing_pressure_kpa(
        vertical_load_kn=10000.0,
        footing_length_m=10.0,
        footing_width_m=5.0,
        eccentricity_m=1.0,
    )
    assert eccentric == 320.0


def test_foundation_and_settlement_states() -> None:
    result = foundation.foundation_assessment(
        vertical_load_kn=10000.0,
        footing_length_m=10.0,
        footing_width_m=5.0,
        allowable_pressure_kpa=250.0,
    )
    assert result["state"] == "acceptable"
    settled = foundation.differential_settlement_assessment(
        settlement_a_mm=80.0, settlement_b_mm=20.0, span_m=40.0
    )
    assert settled["differential_mm"] == 60.0
    assert settled["state"] == "settlement_severe"


def test_pile_capacity_and_group() -> None:
    capacity = foundation.pile_capacity_kn(
        shaft_friction_kpa=50.0, pile_diameter_m=1.0, pile_length_m=20.0, end_bearing_kpa=2000.0
    )
    # Shaft 50*pi*20 = 3142; toe 2000*pi/4 = 1571.
    assert capacity == pytest.approx(4712.0, abs=5.0)
    group = foundation.pile_group_assessment(
        pile_count=10, single_capacity_kn=capacity, group_efficiency=0.8, applied_load_kn=30000.0
    )
    assert group["state"] == "acceptable"
    assert group["group_capacity_kn"] == pytest.approx(37699.0, abs=50.0)


def _raft(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "raft_ground": "dense_sand",
        "raft_length_m": 20.0,
        "raft_width_m": 10.0,
        "vertical_load_kn": 20_000.0,
        "eccentricity_m": 1.0,
        "allowable_pressure_kpa": 250.0,
    }
    values.update(overrides)
    return foundation.raft_settlement_assessment(**values)  # type: ignore[arg-type]


def test_raft_pressure_and_settlement() -> None:
    # 20,000 kN on 200 m2 is 100 kPa mean; eccentricity 1 m
    # on 20 m lifts the edge to 130 kPa; dense sand settles
    # 100/60,000 m, about 1.67 mm.
    sound = _raft()
    assert sound["mean_pressure_kpa"] == 100.0
    assert sound["edge_pressure_kpa"] == 130.0
    assert sound["settlement_mm"] == pytest.approx(1.67, abs=0.01)
    assert sound["state"] == "raft_spreads_load_soundly"
    soft = _raft(raft_ground="soft_clay", vertical_load_kn=100_000.0, allowable_pressure_kpa=900.0)
    assert soft["settlement_mm"] == 62.5
    assert soft["state"] == "settlement_governs_deck_levels"
    outside = _raft(eccentricity_m=4.0)
    assert outside["state"] == "load_outside_kern_edge_lifts"
    unknown = _raft(raft_ground="peat")
    assert unknown["state"] == "ground_type_unknown_soft_clay_assumed"
