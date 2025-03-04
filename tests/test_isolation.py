"""Seismic isolation period and displacement screening."""

from __future__ import annotations

import pytest

from spanmark import isolation
from spanmark.errors import ValidationError

_BASE = {
    "mass_t": 5_000.0,
    "stiffness_kn_per_m": 20_000.0,
    "damping_ratio": 0.2,
    "spectral_acceleration_g": 0.3,
    "moat_clearance_mm": 400.0,
    "bearing_displacement_capacity_mm": 500.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return isolation.isolation_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_period_and_damping_reduction() -> None:
    assert isolation.isolated_period_s(mass_t=5_000.0, stiffness_kn_per_m=20_000.0) == 3.1416
    assert isolation.damping_reduction(damping_ratio=0.2) == 0.5
    assert isolation.damping_reduction(damping_ratio=0.03) == 1.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["displacement_demand_mm"] == 367.877
    assert answer["state"] == "acceptable"
    assert _assess(bearing_displacement_capacity_mm=100.0)["state"] == (
        "bearing_displacement_exceeded"
    )
    assert _assess(moat_clearance_mm=100.0)["state"] == "moat_clearance_insufficient"
    assert _assess(damping_ratio=0.4)["state"] == "damping_claim_excessive"


def test_isolation_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(damping_ratio=0.9)


_RECENTER = {
    "characteristic_strength_kn": 800.0,
    "post_yield_stiffness_kn_m": 4_000.0,
    "displacement_mm": 300.0,
    "weight_kn": 20_000.0,
    "residual_limit_mm": 50.0,
}


def _recenter(**overrides: float) -> dict[str, object]:
    return isolation.recentering_assessment(**{**_RECENTER, **overrides})  # type: ignore[arg-type]


def test_recentering_states() -> None:
    answer = _recenter()
    assert answer["recentering_ratio"] == 1.5
    assert answer["state"] == "acceptable"
    assert _recenter(characteristic_strength_kn=4_000.0)["state"] == (
        "characteristic_strength_high"
    )
    assert _recenter(post_yield_stiffness_kn_m=1_000.0)["state"] == ("recentering_insufficient")
    with pytest.raises(ValidationError):
        _recenter(displacement_mm=0.0)
