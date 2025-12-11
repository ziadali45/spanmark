"""Bearing seat width against seismic unseating."""

from __future__ import annotations

import pytest

from spanmark import seat
from spanmark.errors import ValidationError


def _assess(**overrides: float) -> dict[str, object]:
    inputs = {
        "seat_width_mm": 800.0,
        "seismic_displacement_mm": 250.0,
        "girder_spacing_mm": 1_000.0,
        "skew_degrees": 10.0,
        "span_mm": 30_000.0,
        "temperature_drop_c": 30.0,
        "expansion_per_c": 0.000012,
        "tolerance_mm": 25.0,
    }
    inputs.update(overrides)
    return seat.seat_assessment(**inputs)  # type: ignore[arg-type]


def test_skew_and_thermal_deductions() -> None:
    assert seat.skew_loss_mm(girder_spacing_mm=1_000.0, skew_degrees=10.0) == 176.33
    shortening = seat.thermal_shortening_mm(
        span_mm=30_000.0, temperature_drop_c=30.0, expansion_per_c=0.000012
    )
    assert shortening == 10.8


def test_acceptable_seat_reports_remainder() -> None:
    answer = _assess()
    assert answer["remaining_bearing_mm"] == 337.87
    assert answer["state"] == "acceptable"


def test_low_and_lost_bearing_are_named() -> None:
    assert _assess(seat_width_mm=500.0)["state"] == "remaining_bearing_low"
    lost = _assess(seat_width_mm=400.0)
    assert lost["remaining_bearing_mm"] == -62.13
    assert lost["state"] == "unseating_expected"


def test_seat_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        seat.skew_loss_mm(girder_spacing_mm=1_000.0, skew_degrees=90.0)
    with pytest.raises(ValidationError):
        _assess(seat_width_mm=0.0)


_EXTENDER = {
    "existing_seat_mm": 300.0,
    "required_seat_mm": 600.0,
    "extender_length_mm": 400.0,
    "anchor_capacity_kn": 3_000.0,
    "girder_reaction_kn": 1_000.0,
    "drop_height_mm": 25.0,
}


def _extender(**overrides: float) -> dict[str, object]:
    return seat.extender_assessment(**{**_EXTENDER, **overrides})  # type: ignore[arg-type]


def test_extender_acceptable() -> None:
    answer = _extender()
    assert answer["total_seat_mm"] == 700.0
    assert answer["impact_load_kn"] == 1_250.0
    assert answer["state"] == "acceptable"


def test_extender_failure_states() -> None:
    assert _extender(extender_length_mm=200.0)["state"] == "extended_seat_still_short"
    assert _extender(anchor_capacity_kn=1_200.0)["state"] == "anchor_capacity_exceeded"
    assert _extender(drop_height_mm=80.0, anchor_capacity_kn=5_000.0)["state"] == (
        "drop_height_excessive"
    )
    with pytest.raises(ValidationError):
        _extender(existing_seat_mm=0.0)


def test_bearing_seat_pressure_workable() -> None:
    result = seat.bearing_seat_pressure(
        reaction_kn=800.0,
        bearing_length_mm=400.0,
        bearing_width_mm=300.0,
        eccentricity_mm=25.0,
        pressure_limit_mpa=15.0,
    )
    assert result["mean_pressure_mpa"] == 6.6667
    assert result["peak_pressure_mpa"] == 9.1667
    assert result["peak_utilisation"] == 0.6111
    assert result["state"] == "seat_pressure_workable"


def test_bearing_seat_outside_middle_third() -> None:
    result = seat.bearing_seat_pressure(
        reaction_kn=800.0,
        bearing_length_mm=400.0,
        bearing_width_mm=300.0,
        eccentricity_mm=100.0,
        pressure_limit_mpa=20.0,
    )
    assert result["peak_pressure_mpa"] == 16.6667
    assert result["state"] == "reaction_outside_middle_third"
