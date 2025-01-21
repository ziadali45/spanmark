"""EPS geofoam creep and buoyancy screening."""

from __future__ import annotations

import pytest

from spanmark import geofoam
from spanmark.errors import ValidationError

_BASE = {
    "applied_stress_kpa": 20.0,
    "compressive_resistance_kpa": 100.0,
    "block_width_m": 10.0,
    "submerged_depth_m": 1.5,
    "foam_density_kn_m3": 0.2,
    "ballast_kn_per_m": 200.0,
    "cover_depth_m": 0.8,
}


def _assess(**overrides: float) -> dict[str, object]:
    return geofoam.geofoam_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_uplift() -> None:
    uplift = geofoam.uplift_kn_per_m(
        block_width_m=10.0, submerged_depth_m=1.5, foam_density_kn_m3=0.2
    )
    assert uplift == 144.15


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["stress_share"] == 0.2
    assert answer["state"] == "acceptable"
    assert _assess(applied_stress_kpa=120.0)["state"] == "compressive_resistance_exceeded"
    assert _assess(ballast_kn_per_m=100.0)["state"] == "buoyancy_exceeds_ballast"
    assert _assess(cover_depth_m=0.3)["state"] == "cover_depth_insufficient"
    assert _assess(applied_stress_kpa=40.0)["state"] == "creep_stress_high"


def test_geofoam_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(cover_depth_m=-0.1)
