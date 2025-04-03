"""Hydraulics: blockage, afflux, freeboard, drag, flow regime."""

from __future__ import annotations

import pytest

from spanmark import hydraulics
from spanmark.errors import ValidationError


def test_velocity_head_and_blockage_share() -> None:
    # 4.43 m/s carries about a metre of velocity head.
    assert hydraulics.velocity_head_m(4.43) == pytest.approx(1.0, abs=0.01)
    assert hydraulics.blockage_pct(30.0, 20.0, 400.0) == 12.5
    with pytest.raises(ValidationError, match="must not exceed waterway area"):
        hydraulics.blockage_pct(300.0, 200.0, 400.0)


def test_contracted_velocity_by_continuity() -> None:
    # Halving the opening doubles the mean velocity.
    assert hydraulics.contracted_velocity_m_s(2.0, 400.0, 200.0) == 4.0
    with pytest.raises(ValidationError, match="blocked_area_m2 must be below waterway_area_m2"):
        hydraulics.contracted_velocity_m_s(2.0, 400.0, 400.0)


def test_afflux_is_velocity_head_difference() -> None:
    rise = hydraulics.afflux_m(2.0, 4.0)
    assert rise == pytest.approx(0.612, abs=0.001)
    assert hydraulics.afflux_m(3.0, 3.0) == 0.0


def test_freeboard_clear_when_gap_survives_afflux() -> None:
    result = hydraulics.freeboard_assessment(
        soffit_elevation_m=12.0,
        design_flood_elevation_m=10.5,
        approach_velocity_m_s=2.0,
        pier_area_m2=30.0,
        debris_area_m2=20.0,
        waterway_area_m2=400.0,
    )
    assert result["state"] == "clear"
    assert result["nominal_freeboard_m"] == 1.5
    assert result["effective_freeboard_m"] == pytest.approx(1.438, abs=0.001)
    assert result["blockage_pct"] == 12.5


def test_freeboard_inadequate_and_deck_submerged() -> None:
    tight = hydraulics.freeboard_assessment(
        soffit_elevation_m=11.0,
        design_flood_elevation_m=10.5,
        approach_velocity_m_s=2.0,
        pier_area_m2=30.0,
        debris_area_m2=20.0,
        waterway_area_m2=400.0,
    )
    assert tight["state"] == "freeboard_inadequate"
    drowned = hydraulics.freeboard_assessment(
        soffit_elevation_m=10.4,
        design_flood_elevation_m=10.5,
        approach_velocity_m_s=2.0,
        pier_area_m2=30.0,
        debris_area_m2=20.0,
        waterway_area_m2=400.0,
    )
    assert drowned["state"] == "deck_submerged"
    assert float(drowned["effective_freeboard_m"]) < 0.0


def test_blockage_alert_with_generous_freeboard() -> None:
    result = hydraulics.freeboard_assessment(
        soffit_elevation_m=14.0,
        design_flood_elevation_m=10.5,
        approach_velocity_m_s=1.0,
        pier_area_m2=60.0,
        debris_area_m2=80.0,
        waterway_area_m2=400.0,
    )
    assert result["blockage_pct"] == 35.0
    assert result["state"] == "blockage_alert"


def test_debris_clearance_recovers_afflux() -> None:
    gain = hydraulics.debris_clearance_gain_m(
        approach_velocity_m_s=2.0,
        pier_area_m2=30.0,
        debris_area_m2=120.0,
        waterway_area_m2=400.0,
    )
    assert gain > 0.1
    no_debris = hydraulics.debris_clearance_gain_m(
        approach_velocity_m_s=2.0,
        pier_area_m2=30.0,
        debris_area_m2=0.0,
        waterway_area_m2=400.0,
    )
    assert no_debris == 0.0


def test_pier_drag_and_froude_number() -> None:
    # Half of rho * Cd * area * v^2: 0.5*1000*1.5*8*9 = 54 kN.
    assert hydraulics.pier_drag_kn(3.0, 2.0, 4.0, 1.5) == 54.0
    assert hydraulics.froude_number(3.0, 4.0) == pytest.approx(0.479, abs=0.001)
    assert hydraulics.froude_number(8.0, 2.0) > 1.0


def test_manning_channel_capacity() -> None:
    # Area 200, radius 4, slope 0.001, n 0.03: about 531 m3/s.
    capacity = hydraulics.manning_discharge_m3_s(
        channel_area_m2=200.0, hydraulic_radius_m=4.0, slope_m_per_m=0.001, roughness_n=0.03
    )
    assert capacity == pytest.approx(531.0, abs=5.0)
    overgrown = hydraulics.channel_capacity_assessment(
        design_flood_m3_s=500.0,
        channel_area_m2=200.0,
        hydraulic_radius_m=4.0,
        slope_m_per_m=0.001,
        roughness_n=0.06,
    )
    assert overgrown["state"] == "channel_undersized"
