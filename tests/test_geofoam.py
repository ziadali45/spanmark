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


_SLIDING = {
    "horizontal_load_kn": 300.0,
    "vertical_load_kn": 2_000.0,
    "interface_friction": 0.6,
    "membrane_present": 0.0,
    "slope_deg": 2.0,
    "key_depth_mm": 150.0,
}


def _sliding(**overrides: float) -> dict[str, object]:
    return geofoam.sliding_assessment(**{**_SLIDING, **overrides})  # type: ignore[arg-type]


def test_sliding_states() -> None:
    answer = _sliding()
    assert answer["sliding_factor"] == 4.0
    assert answer["state"] == "acceptable"
    assert _sliding(horizontal_load_kn=1_500.0)["state"] == "sliding_expected"
    assert _sliding(slope_deg=8.0, key_depth_mm=0.0)["state"] == "slope_unkeyed"
    low = _sliding(membrane_present=1.0, horizontal_load_kn=500.0)
    assert low["state"] == "sliding_factor_low"
    with pytest.raises(ValidationError):
        _sliding(interface_friction=3.0)
