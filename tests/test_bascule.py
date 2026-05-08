"""Tests for bascule counterweight balance."""

from spanmark.bascule import counterweight_balance


def test_counterweight_balance() -> None:
    result = counterweight_balance(
        leaf_weight_kn=2000.0,
        leaf_cg_distance_m=10.0,
        counterweight_arm_m=4.0,
    )
    assert result["counterweight_kn"] == 4750.0
    assert result["residual_seating_moment_knm"] == 1000.0
    assert result["state"] == "leaf_balanced_with_seating_margin"
