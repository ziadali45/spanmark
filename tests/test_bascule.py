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


def test_opening_time() -> None:
    from spanmark.bascule import opening_time

    result = opening_time(
        leaf_angle_deg=80.0,
        drive_power_kw=50.0,
        residual_moment_knm=1000.0,
        friction_moment_knm=200.0,
    )
    assert result["opening_seconds"] > 0.0
    assert result["state"] in {"opening_slow_traffic_impact", "opening_ordinary", "opening_brisk"}
