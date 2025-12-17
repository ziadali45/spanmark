"""Culvert inlet/outlet control screening."""

from __future__ import annotations

import pytest

from spanmark import culvert
from spanmark.errors import ValidationError


def test_barrel_area_and_inlet_capacity() -> None:
    assert culvert.barrel_area_m2(2.0) == 3.1416
    assert culvert.inlet_capacity_m3_s(diameter_m=2.0, headwater_m=1.0) == 8.349


def test_outlet_capacity_manning_full_bore() -> None:
    capacity = culvert.outlet_capacity_m3_s(diameter_m=2.0, slope_m_per_m=0.01, roughness_n=0.013)
    assert capacity == 15.22


def test_assessment_governed_by_inlet() -> None:
    answer = culvert.culvert_assessment(
        diameter_m=2.0,
        design_flow_m3_s=6.0,
        headwater_m=1.0,
        slope_m_per_m=0.01,
        roughness_n=0.013,
        blockage_pct=0.0,
    )
    assert answer["control"] == "inlet"
    assert answer["governing_capacity_m3_s"] == 8.349
    assert answer["headwater_ratio"] == 0.5
    assert answer["state"] == "adequate"


def test_blockage_makes_barrel_undersized() -> None:
    answer = culvert.culvert_assessment(
        diameter_m=2.0,
        design_flow_m3_s=6.0,
        headwater_m=1.0,
        slope_m_per_m=0.01,
        roughness_n=0.013,
        blockage_pct=50.0,
    )
    assert answer["governing_capacity_m3_s"] == 4.175
    assert answer["state"] == "undersized"


def test_culvert_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        culvert.barrel_area_m2(0.0)
    with pytest.raises(ValidationError):
        culvert.culvert_assessment(
            diameter_m=2.0,
            design_flow_m3_s=6.0,
            headwater_m=1.0,
            slope_m_per_m=0.01,
            roughness_n=0.013,
            blockage_pct=99.0,
        )


def _screen(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "screen_kind": "inclined_grille",
        "barrel_diameter_m": 2.0,
        "design_flow_m3_s": 4.0,
        "debris_blockage_pct": 10.0,
        "screen_angle_deg": 45.0,
        "cleaning_interval_months": 6,
    }
    values.update(overrides)
    return culvert.debris_screen_assessment(**values)  # type: ignore[arg-type]


def test_debris_screen_trade() -> None:
    # Inclined grille blocks 20% clean; 10% debris leaves
    # 72% of the 3.14 m2 barrel open, velocity about 1.77.
    clean = _screen()
    assert clean["open_area_share"] == 0.72
    assert clean["approach_velocity_m_s"] == pytest.approx(1.77, abs=0.02)
    assert clean["state"] == "screen_trade_holds"
    matted = _screen(debris_blockage_pct=50.0)
    assert matted["open_area_share"] == 0.4
    assert matted["state"] == "screen_and_debris_halve_barrel"
    flat = _screen(screen_angle_deg=10.0)
    assert flat["state"] == "screen_too_flat_to_shed"
    neglected = _screen(cleaning_interval_months=24)
    assert neglected["state"] == "cleaning_interval_over_a_year"
    unknown = _screen(screen_kind="netting")
    assert unknown["state"] == "screen_type_unknown_no_screen_assumed"
