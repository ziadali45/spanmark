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


def test_anchorage_slip_costs_short_tendons_most() -> None:
    # 195 GPa over 6 mm in 30 m: 195000 * 6 / 30000 = 39 MPa.
    assert prestress.anchorage_slip_loss_mpa(slip_mm=6.0, tendon_length_m=30.0) == 39.0
    assert prestress.anchorage_slip_loss_mpa(slip_mm=6.0, tendon_length_m=10.0) == 117.0
    assert prestress.anchorage_slip_loss_mpa(slip_mm=0.0, tendon_length_m=30.0) == 0.0


def test_elastic_shortening_scales_with_modular_ratio() -> None:
    # 10 MPa concrete stress, ratio 195/39 = 5, loss 50 MPa.
    loss = prestress.elastic_shortening_loss_mpa(
        concrete_stress_mpa=10.0, concrete_modulus_gpa=39.0
    )
    assert loss == 50.0


def test_time_losses_exact() -> None:
    # Creep coefficient 2 on the 50 MPa elastic loss above.
    creep = prestress.creep_loss_mpa(
        creep_coefficient=2.0, concrete_stress_mpa=10.0, concrete_modulus_gpa=39.0
    )
    assert creep == 100.0
    # 300 microstrain at 195 GPa is 58.5 MPa.
    assert prestress.shrinkage_loss_mpa(shrinkage_microstrain=300.0) == 58.5
    # 2.5 percent of 1400 MPa.
    assert prestress.relaxation_loss_mpa(initial_stress_mpa=1400.0, relaxation_pct=2.5) == 35.0


def test_friction_inputs_validated() -> None:
    with pytest.raises(ValidationError):
        prestress.friction_force_kn(-1.0, distance_m=10.0, angle_change_rad=0.1)
    with pytest.raises(ValidationError):
        prestress.friction_force_kn(100.0, distance_m=10.0, angle_change_rad=7.0)
