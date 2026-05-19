"""Tests for single lane queueing."""

from spanmark.lane_queueing import single_lane_queue


def test_single_lane_queue() -> None:
    result = single_lane_queue(
        arrival_vehicles_per_hour=800.0,
        service_vehicles_per_hour=1000.0,
    )
    assert result["utilisation"] == 0.8
    assert result["mean_queue_vehicles"] == 3.2
    assert result["state"] == "queue_delay_material"
