"""Tests for prestress loss accounting."""

from spanmark.prestress_loss import total_loss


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
    from spanmark.prestress_loss import friction_loss

    result = friction_loss(
        jacking_force_kn=5000.0,
        tendon_length_m=50.0,
        total_angle_change_rad=0.5,
    )
    assert result["far_end_force_kn"] == 4093.6538
    assert result["state"] == "friction_loss_material"
