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


def test_wingwall_length() -> None:
    from spanmark.headwall import wingwall_length

    result = wingwall_length(
        embankment_height_m=4.0,
        side_slope_horizontal_per_vertical=1.5,
        culvert_width_m=2.0,
    )
    assert result["long_wingwall_m"] == 6.5
    assert result["total_wingwall_m"] == 13.0
    assert result["state"] == "wingwalls_standard"
