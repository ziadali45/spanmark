"""Noise barrier diffraction and leakage screening."""

from __future__ import annotations

import pytest

from spanmark import noise
from spanmark.errors import ValidationError

_BASE = {
    "source_height_m": 0.5,
    "barrier_height_m": 4.0,
    "receiver_height_m": 1.5,
    "source_distance_m": 10.0,
    "receiver_distance_m": 30.0,
    "frequency_hz": 500.0,
    "panel_mass_kg_m2": 25.0,
    "gap_share": 0.002,
    "required_loss_db": 10.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return noise.noise_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_path_difference_and_insertion_loss() -> None:
    difference = noise.path_difference_m(
        source_height_m=0.5,
        barrier_height_m=4.0,
        receiver_height_m=1.5,
        source_distance_m=10.0,
        receiver_distance_m=30.0,
    )
    assert difference == 0.6863
    assert noise.insertion_loss_db(path_difference_m_value=0.5, frequency_hz=500.0) == 15.072


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["achieved_loss_db"] == 16.336
    assert answer["state"] == "acceptable"
    low = _assess(barrier_height_m=1.0, receiver_height_m=6.0)
    assert low["state"] == "barrier_below_sight_line"
    assert _assess(gap_share=0.05)["state"] == "gap_leakage_high"
    assert _assess(required_loss_db=20.0)["state"] == "insertion_loss_low"


def test_noise_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(gap_share=2.0)
