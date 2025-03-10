"""Movable-span balance against drive capacity."""

from __future__ import annotations

import pytest

from spanmark import movable
from spanmark.errors import ValidationError
from spanmark.validation import weight_moment_knm

_INPUTS = {
    "leaf_mass_tonnes": 400.0,
    "leaf_centre_m": 10.0,
    "counterweight_mass_tonnes": 800.0,
    "counterweight_centre_m": 4.9,
    "wind_moment_knm": 500.0,
    "friction_moment_knm": 200.0,
    "drive_capacity_knm": 2_000.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return movable.bascule_assessment(**{**_INPUTS, **overrides})  # type: ignore[arg-type]


def test_gravity_moment_uses_shared_gravity() -> None:
    moment = weight_moment_knm(mass_tonnes=400.0, centre_distance_m=10.0)
    assert moment == 39_240.0


def test_balanced_leaf_is_acceptable() -> None:
    answer = _assess()
    assert answer["counterweight_moment_knm"] == 38_455.2
    assert answer["imbalance_knm"] == 784.8
    assert answer["drive_demand_knm"] == 1_484.8
    assert answer["state"] == "acceptable"


def test_drive_and_balance_failures_are_named() -> None:
    assert _assess(drive_capacity_knm=1_000.0)["state"] == "drive_capacity_exceeded"
    heavy = _assess(counterweight_centre_m=4.0, drive_capacity_knm=20_000.0)
    assert heavy["state"] == "leaf_out_of_balance"
    assert _assess(drive_capacity_knm=1_600.0)["state"] == "drive_margin_low"


def test_bascule_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(leaf_mass_tonnes=0.0)
    with pytest.raises(ValidationError):
        weight_moment_knm(mass_tonnes=10.0, centre_distance_m=-1.0)
