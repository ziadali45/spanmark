"""Prestress losses: friction first, then the rest of the ledger."""

from __future__ import annotations

import math

import pytest

from spanmark import prestress
from spanmark.errors import ValidationError


def test_friction_decays_with_angle_and_distance() -> None:
    # exponent = 0.19 * 0.5 + 0.005 * 40 = 0.295
    expected = round(1000.0 * math.exp(-0.295), 2)
    assert prestress.friction_force_kn(1000.0, distance_m=40.0, angle_change_rad=0.5) == expected
    assert prestress.friction_loss_pct(distance_m=40.0, angle_change_rad=0.5) == pytest.approx(
        100.0 - expected / 10.0, abs=0.01
    )


def test_straight_short_tendon_keeps_its_force() -> None:
    assert prestress.friction_force_kn(500.0, distance_m=0.0, angle_change_rad=0.0) == 500.0
    assert prestress.friction_loss_pct(distance_m=0.0, angle_change_rad=0.0) == 0.0


def test_friction_inputs_validated() -> None:
    with pytest.raises(ValidationError):
        prestress.friction_force_kn(-1.0, distance_m=10.0, angle_change_rad=0.1)
    with pytest.raises(ValidationError):
        prestress.friction_force_kn(100.0, distance_m=10.0, angle_change_rad=7.0)
