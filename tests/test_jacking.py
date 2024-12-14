"""Synchronous jacking lift screening for bearing replacement."""

from __future__ import annotations

import pytest

from spanmark import jacking
from spanmark.errors import ValidationError


def _assess(**overrides: float) -> dict[str, object]:
    inputs: dict[str, object] = {
        "span_weight_kn": 8_000.0,
        "jack_count": 8,
        "load_factor": 1.2,
        "jack_capacity_kn": 1_500.0,
        "lift_mm": 15.0,
        "differential_lift_mm": 1.0,
        "piston_area_cm2": 200.0,
        "support_area_m2": 0.25,
    }
    inputs.update(overrides)
    return jacking.jacking_assessment(**inputs)  # type: ignore[arg-type]


def test_worst_jack_load_and_oil_volume() -> None:
    assert jacking.jack_load_kn(span_weight_kn=8_000.0, jack_count=8, load_factor=1.2) == 1_200.0
    volume = jacking.lift_volume_litres(piston_area_cm2=200.0, lift_mm=15.0, jack_count=8)
    assert volume == 2.4


def test_acceptable_lift_reports_utilisation() -> None:
    answer = _assess()
    assert answer["jack_utilisation"] == 0.8
    assert answer["support_pressure_mpa"] == 4.8
    assert answer["state"] == "acceptable"


def test_overload_sync_and_pressure_are_named() -> None:
    assert _assess(span_weight_kn=12_000.0)["state"] == "jack_overloaded"
    assert _assess(differential_lift_mm=3.0)["state"] == "lift_out_of_sync"
    assert _assess(support_area_m2=0.05)["state"] == "support_pressure_high"


def test_jacking_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        jacking.jack_load_kn(span_weight_kn=8_000.0, jack_count=0, load_factor=1.2)
    with pytest.raises(ValidationError):
        _assess(load_factor=0.5)
