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
