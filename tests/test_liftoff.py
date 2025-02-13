"""Tendon lift-off force and elongation screening."""

from __future__ import annotations

import pytest

from spanmark import liftoff
from spanmark.errors import ValidationError

_BASE = {
    "measured_force_kn": 3_000.0,
    "design_force_kn": 3_200.0,
    "measured_elongation_mm": 220.0,
    "length_m": 40.0,
    "area_mm2": 2_850.0,
    "modulus_gpa": 195.0,
    "wedge_seating_mm": 4.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return liftoff.liftoff_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_expected_elongation() -> None:
    elongation = liftoff.elastic_extension_mm(
        force_kn=3_000.0, length_m=40.0, area_mm2=2_850.0, modulus_gpa=195.0
    )
    assert elongation == 215.9244


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["force_share"] == 0.9375
    assert answer["state"] == "acceptable"
    assert _assess(measured_force_kn=2_500.0)["state"] == "force_below_design_share"
    assert _assess(measured_elongation_mm=260.0)["state"] == "elongation_deviation_high"
    seating = _assess(wedge_seating_mm=9.0, measured_elongation_mm=225.0)
    assert seating["state"] == "wedge_seating_excessive"


def test_liftoff_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(wedge_seating_mm=-1.0)


_RESTRESS = {
    "current_force_kn": 1_800.0,
    "target_force_kn": 2_200.0,
    "strand_yield_kn": 3_000.0,
    "jack_capacity_kn": 3_000.0,
    "tail_length_mm": 400.0,
    "grip_length_mm": 250.0,
}


def _restress(**overrides: float) -> dict[str, object]:
    return liftoff.restress_assessment(**{**_RESTRESS, **overrides})  # type: ignore[arg-type]


def test_restress_states() -> None:
    answer = _restress()
    assert answer["force_deficit_kn"] == 400.0
    assert answer["state"] == "acceptable"
    assert _restress(tail_length_mm=100.0)["state"] == "tail_too_short_to_grip"
    assert _restress(target_force_kn=2_600.0)["state"] == "target_above_yield_share"
    assert _restress(jack_capacity_kn=2_000.0)["state"] == "jack_capacity_insufficient"
    assert _restress(current_force_kn=2_300.0)["state"] == "no_restress_needed"
    with pytest.raises(ValidationError):
        _restress(tail_length_mm=-1.0)
