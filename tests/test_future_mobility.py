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


def test_platoon_loading_bands() -> None:
    exceeds = platoon_loading(
        trucks_in_platoon=10, truck_weight_t=40.0, headway_m=5.0, span_m=200.0
    )
    assert exceeds["trucks_on_span"] == 10
    assert exceeds["load_on_span_t"] == 400.0
    assert exceeds["state"] == "platoon_load_exceeds_conventional_rating"
    material = platoon_loading(
        trucks_in_platoon=6, truck_weight_t=40.0, headway_m=10.0, span_m=150.0
    )
    assert material["load_on_span_t"] == 240.0
    assert material["state"] == "platoon_load_material_review_rating"
    within = platoon_loading(trucks_in_platoon=5, truck_weight_t=40.0, headway_m=10.0, span_m=100.0)
    assert within["state"] == "platoon_load_within_rating"


def test_lane_position_wear_bands() -> None:
    concentrated = lane_position_wear(lateral_wander_m=0.3)
    assert concentrated["concentration_factor"] == 12.1667
    assert concentrated["state"] == "wear_concentrated"
    distributed = lane_position_wear(lateral_wander_m=1.0)
    assert distributed["concentration_factor"] == 3.65
    assert distributed["state"] == "wear_distributed"
