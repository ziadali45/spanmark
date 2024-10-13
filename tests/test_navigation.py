"""Navigation: air draft, channel fit, vessel collision."""

from __future__ import annotations

import pytest

from spanmark import navigation


def test_clearance_and_channel_ratio() -> None:
    clearance = navigation.air_draft_clearance_m(
        soffit_elevation_m=32.0, water_level_m=4.5, vessel_air_draft_m=25.0
    )
    assert clearance == pytest.approx(2.5)
    assert navigation.channel_width_ratio(120.0, 24.0) == pytest.approx(5.0)


def test_collision_energy_force_and_probability() -> None:
    energy = navigation.collision_energy_mj(
        vessel_tonnes=20_000.0,
        speed_m_s=4.0,
        added_mass_factor=1.4,
        eccentricity_factor=0.7,
    )
    # Half of 20,000 tonnes at 4 m/s, factored, is 156.8 MJ.
    assert energy == pytest.approx(156.8, abs=0.5)
    assert navigation.impact_force_mn(energy, 2.0) == pytest.approx(78.4, abs=0.5)
    probability = navigation.aberrancy_probability(
        transits_per_year=2000.0, aberrancy_rate=0.001, geometric_probability=0.05
    )
    # 2000 transits, one aberrant in a thousand, one path in
    # twenty reaching the pier: a strike every ten years.
    assert probability == pytest.approx(0.1)


def _assess(
    *, vessel_air_draft_m: float = 25.0, pier_capacity_mn: float = 120.0
) -> dict[str, object]:
    return navigation.navigation_assessment(
        soffit_elevation_m=32.0,
        highest_water_level_m=4.5,
        vessel_air_draft_m=vessel_air_draft_m,
        channel_width_m=120.0,
        vessel_beam_m=24.0,
        vessel_tonnes=20_000.0,
        transit_speed_m_s=4.0,
        pier_capacity_mn=pier_capacity_mn,
        stopping_distance_m=2.0,
    )


def test_navigation_assessment_states() -> None:
    assessed = _assess()
    assert assessed["state"] == "acceptable"
    assert assessed["air_draft_clearance_m"] == pytest.approx(2.5)
    assert _assess(vessel_air_draft_m=28.0)["state"] == "clearance_negative"
    assert _assess(vessel_air_draft_m=27.0)["state"] == "clearance_margin_low"
    assert _assess(pier_capacity_mn=50.0)["state"] == "impact_exceeds_capacity"


def test_vessel_squat_and_under_keel() -> None:
    # Block 0.8 at 10 knots in depth twice the draft: 0.4 m.
    squat = navigation.vessel_squat_m(
        block_coefficient=0.8, speed_knots=10.0, channel_depth_m=20.0, draft_m=10.0
    )
    assert squat == pytest.approx(0.4)
    fast = navigation.under_keel_assessment(
        channel_depth_m=11.0, draft_m=10.0, block_coefficient=0.8, speed_knots=12.0
    )
    assert fast["state"] == "grounding_risk"
    slow = navigation.under_keel_assessment(
        channel_depth_m=11.0, draft_m=10.0, block_coefficient=0.8, speed_knots=4.0
    )
    assert slow["state"] == "acceptable"
