"""Tests for arch rib thrust."""

from spanmark.arch_rib import arch_thrust


def test_arch_thrust() -> None:
    result = arch_thrust(span_m=80.0, rise_m=16.0, uniform_load_kn_per_m=100.0)
    assert result["horizontal_thrust_kn"] == 5000.0
    assert result["vertical_reaction_kn"] == 4000.0
    assert result["state"] == "arch_proportions_ordinary"


def test_arch_thrust_flat() -> None:
    result = arch_thrust(span_m=80.0, rise_m=6.0, uniform_load_kn_per_m=100.0)
    assert result["state"] == "arch_very_flat_thrust_dominant"


def test_hanger_forces() -> None:
    from spanmark.arch_rib import hanger_forces

    result = hanger_forces(
        deck_load_kn_per_m=80.0,
        hanger_spacing_m=5.0,
        hangers_total=32,
        hanger_capacity_kn=600.0,
    )
    assert result["hanger_tension_kn"] == 400.0
    assert result["hanger_loss_utilisation"] == 1.3333
    assert result["state"] == "hanger_loss_not_tolerated"
