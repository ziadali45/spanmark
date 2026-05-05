"""Tests for network arch hangers."""

from spanmark.network_arch import hanger_efficiency


def test_hanger_efficiency() -> None:
    result = hanger_efficiency(
        hanger_angle_deg=60.0,
        hangers_crossing=3,
        deck_load_kn_per_m=100.0,
        hanger_spacing_m=5.0,
    )
    assert result["vertical_efficiency"] == 0.75
    assert result["state"] == "network_action_strong"


def test_relaxation_check() -> None:
    from spanmark.network_arch import relaxation_check

    result = relaxation_check(hanger_tensions_kn=[500.0, 450.0, 40.0, 480.0])
    assert result["hangers_near_slack"] == 1
    assert result["state"] == "hangers_at_risk_of_slack"
