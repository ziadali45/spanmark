"""Pile drivability blow count screening."""

from __future__ import annotations

import pytest

from spanmark import drivability
from spanmark.errors import ValidationError

_BASE = {
    "hammer_energy_kj": 60.0,
    "efficiency": 0.8,
    "soil_resistance_kn": 2_400.0,
    "driving_stress_mpa": 180.0,
    "stress_limit_mpa": 250.0,
    "pile_length_m": 30.0,
    "driven_depth_m": 30.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return drivability.drivability_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_blow_count() -> None:
    blows = drivability.blow_count_per_m(
        hammer_energy_kj=60.0, efficiency=0.8, soil_resistance_kn=2_400.0
    )
    assert blows == 50.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["blow_count_per_m"] == 50.0
    assert answer["state"] == "acceptable"
    assert _assess(driving_stress_mpa=300.0)["state"] == "driving_stress_exceeded"
    assert _assess(soil_resistance_kn=20_000.0)["state"] == "practical_refusal"
    assert _assess(driven_depth_m=24.0)["state"] == "pile_not_at_depth"


def test_drivability_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(efficiency=1.5)
