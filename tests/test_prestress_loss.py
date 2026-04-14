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
