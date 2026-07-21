"""Tests for future mobility loading."""

from spanmark.future_mobility import lane_position_wear, platoon_loading


def test_platoon_loading() -> None:
    result = platoon_loading(
        trucks_in_platoon=5,
        truck_weight_t=40.0,
        headway_m=10.0,
        span_m=100.0,
    )
    assert result["trucks_on_span"] == 4
    assert result["load_on_span_t"] == 160.0


def test_lane_position_wear() -> None:
    result = lane_position_wear(lateral_wander_m=0.1)
    assert result["concentration_factor"] == 36.5
    assert result["state"] == "wear_highly_concentrated_design_for_channelisation"
