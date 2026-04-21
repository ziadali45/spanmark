"""Tests for headwall stability."""

from spanmark.headwall import wall_stability


def test_wall_stability() -> None:
    result = wall_stability(
        wall_weight_kn_per_m=120.0,
        earth_thrust_kn_per_m=40.0,
        thrust_height_m=1.0,
        base_width_m=1.5,
    )
    assert result["sliding_factor"] == 1.5
    assert result["overturning_factor"] == 2.25
    assert result["state"] == "headwall_stability_marginal"
