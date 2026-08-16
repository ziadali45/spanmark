"""Tests for prestress loss accounting."""

import pytest

from spanmark.errors import ValidationError
from spanmark.prestress_loss import friction_loss, total_loss


def test_total_loss() -> None:
    result = total_loss(
        jacking_stress_mpa=1400.0,
        elastic_shortening_mpa=60.0,
        creep_mpa=120.0,
        shrinkage_mpa=50.0,
        relaxation_mpa=40.0,
        anchorage_slip_mpa=30.0,
    )
    assert result["total_loss_mpa"] == 300.0
    assert result["effective_stress_mpa"] == 1100.0
    assert result["largest_component"] == "creep"
    assert result["state"] == "prestress_losses_ordinary"


def test_friction_loss() -> None:
    result = friction_loss(
        jacking_force_kn=5000.0,
        tendon_length_m=50.0,
        total_angle_change_rad=0.5,
    )
    assert result["far_end_force_kn"] == 4093.6538
    assert result["state"] == "friction_loss_material"


def test_total_loss_bands() -> None:
    excessive = total_loss(
        jacking_stress_mpa=1000.0,
        elastic_shortening_mpa=80.0,
        creep_mpa=160.0,
        shrinkage_mpa=70.0,
        relaxation_mpa=50.0,
        anchorage_slip_mpa=40.0,
    )
    assert excessive["total_loss_mpa"] == 400.0
    assert excessive["loss_share"] == 0.4
    assert excessive["state"] == "prestress_losses_excessive"
    high = total_loss(
        jacking_stress_mpa=1000.0,
        elastic_shortening_mpa=60.0,
        creep_mpa=120.0,
        shrinkage_mpa=50.0,
        relaxation_mpa=40.0,
        anchorage_slip_mpa=30.0,
    )
    assert high["loss_share"] == 0.3
    assert high["state"] == "prestress_losses_high"
    with pytest.raises(ValidationError, match="creep loss must not be negative"):
        total_loss(
            jacking_stress_mpa=1000.0,
            elastic_shortening_mpa=60.0,
            creep_mpa=-1.0,
            shrinkage_mpa=50.0,
            relaxation_mpa=40.0,
            anchorage_slip_mpa=30.0,
        )


def test_friction_loss_bands() -> None:
    severe = friction_loss(
        jacking_force_kn=5000.0, tendon_length_m=100.0, total_angle_change_rad=2.0
    )
    assert severe["loss_share"] > 0.3
    assert severe["state"] == "friction_loss_severe_stress_both_ends"
    modest = friction_loss(
        jacking_force_kn=5000.0, tendon_length_m=10.0, total_angle_change_rad=0.1
    )
    assert modest["loss_share"] < 0.15
    assert modest["state"] == "friction_loss_modest"
