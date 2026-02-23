"""Modular expansion joint gap and gland screening."""

from __future__ import annotations

import pytest

from spanmark import modular_joint
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "total_movement_mm": 240.0,
    "gap_count": 4,
    "unevenness_factor": 1.2,
    "installed_gap_mm": 30.0,
    "gland_free_width_mm": 120.0,
    "centre_beam_span_m": 3.0,
    "wheel_load_kn": 100.0,
    "beam_capacity_kn": 100.0,
}


_assess = assess_with(_BASE, modular_joint.modular_joint_assessment)


def test_movement_per_gap_and_gland_strain() -> None:
    per_gap = modular_joint.movement_per_gap_mm(
        total_movement_mm=240.0, gap_count=4, unevenness_factor=1.2
    )
    assert per_gap == 72.0
    assert modular_joint.gland_strain(gap_opening_mm=66.0, gland_free_width_mm=120.0) == 0.55


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["maximum_gap_opening_mm"] == 66.0
    assert answer["state"] == "acceptable"
    assert _assess(total_movement_mm=400.0)["state"] == "gap_opening_excessive"
    assert _assess(gland_free_width_mm=80.0)["state"] == "gland_strain_high"
    assert _assess(beam_capacity_kn=50.0)["state"] == "centre_beam_overloaded"


def test_modular_joint_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(gap_count=0)


_PLOUGH = {
    "beam_height_above_deck_mm": 3.0,
    "plough_speed_kmh": 30.0,
    "impact_capacity_kn": 200.0,
    "blade_mass_kg": 400.0,
    "spring_rate_kn_mm": 1.0,
    "deflection_mm": 100.0,
}


def _plough(**overrides: float) -> dict[str, object]:
    return modular_joint.plough_assessment(**{**_PLOUGH, **overrides})  # type: ignore[arg-type]


def test_plough_states() -> None:
    answer = _plough()
    assert answer["trip_force_kn"] == 100.0
    assert answer["state"] == "acceptable"
    assert _plough(beam_height_above_deck_mm=25.0)["state"] == "beam_proud_of_deck"
    assert _plough(spring_rate_kn_mm=3.0)["state"] == "trip_force_exceeds_capacity"
    fast = _plough(plough_speed_kmh=80.0, blade_mass_kg=2_000.0)
    assert fast["state"] == "impact_energy_excessive"
    with pytest.raises(ValidationError):
        _plough(beam_height_above_deck_mm=200.0)


def _support(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "bearing_material": "ptfe_pad",
        "years_in_service": 10.0,
        "axles_per_day": 5_000,
        "measured_play_mm": 1.0,
        "allowable_play_mm": 5.0,
        "replacement_cost_cents": 4_500_000,
    }
    values.update(overrides)
    return modular_joint.support_bar_assessment(**values)  # type: ignore[arg-type]


def test_support_bar_wear_counts_passages() -> None:
    # 5,000 axles/day for 10 years is 18.25M passages; PTFE
    # at 0.4 mm per million predicts 7.3 mm of wear, far
    # beyond the 1 mm play measured, so wear is flagged.
    worn = _support()
    assert worn["predicted_wear_mm"] == pytest.approx(7.3, abs=0.01)
    assert worn["state"] == "wear_faster_than_measured_play"
    quiet = _support(axles_per_day=200, measured_play_mm=0.5)
    assert quiet["state"] == "support_bars_serviceable"
    assert quiet["remaining_years"] > 50
    hammering = _support(axles_per_day=200, measured_play_mm=3.5)
    assert hammering["state"] == "centre_beam_hammering"
    excessive = _support(measured_play_mm=5.0)
    assert excessive["state"] == "centre_beam_play_excessive"
    unknown = _support(bearing_material="cardboard")
    assert unknown["state"] == "bearing_material_unknown_steel_assumed"


def test_joint_noise_at_facade() -> None:
    # Flush gland at 80 km/h, facade 25 m away, background
    # 40 dB: rise 2 dB and no speed or distance term gives
    # 42 dB at the facade.
    quiet = modular_joint.joint_noise_assessment(
        furniture_condition="flush_gland",
        speed_kmh=80.0,
        axles_per_hour_night=600,
        distance_to_facade_m=25.0,
        background_db=40.0,
        vertical_step_mm=0.0,
    )
    assert quiet["facade_noise_db"] == 42.0
    assert quiet["events_per_minute"] == 10.0
    assert quiet["state"] == "joint_noise_tolerable"
    loose = modular_joint.joint_noise_assessment(
        furniture_condition="loose_beam",
        speed_kmh=80.0,
        axles_per_hour_night=600,
        distance_to_facade_m=25.0,
        background_db=40.0,
        vertical_step_mm=0.0,
    )
    assert loose["facade_noise_db"] == 54.0
    assert loose["state"] == "joint_noise_tolerable"
    stepped = modular_joint.joint_noise_assessment(
        furniture_condition="aged_gland",
        speed_kmh=80.0,
        axles_per_hour_night=600,
        distance_to_facade_m=25.0,
        background_db=40.0,
        vertical_step_mm=12.0,
    )
    assert stepped["step_term_db"] == 9.6
    assert stepped["state"] == "vertical_step_hammering_repair_first"
    loud = modular_joint.joint_noise_assessment(
        furniture_condition="raised_beam",
        speed_kmh=120.0,
        axles_per_hour_night=1800,
        distance_to_facade_m=25.0,
        background_db=45.0,
        vertical_step_mm=0.0,
    )
    assert loud["facade_noise_db"] == 64.0
    assert loud["state"] == "night_noise_over_limit"
    unknown = modular_joint.joint_noise_assessment(
        furniture_condition="carpet",
        speed_kmh=80.0,
        axles_per_hour_night=60,
        distance_to_facade_m=25.0,
        background_db=40.0,
        vertical_step_mm=0.0,
    )
    assert unknown["state"] == "furniture_condition_unknown_loose_assumed"
