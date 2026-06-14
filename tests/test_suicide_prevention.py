"""Tests for suicide prevention barriers."""

from spanmark.suicide_prevention import barrier_effectiveness, net_projection


def test_barrier_effectiveness() -> None:
    result = barrier_effectiveness(
        barrier_height_m=2.5,
        coverage_share=1.0,
        climb_resistant=True,
        incidents_before_per_year=10.0,
    )
    assert result["reduction_share"] == 0.95
    assert result["expected_incidents_after"] == 0.5


def test_net_projection() -> None:
    result = net_projection(drop_height_m=20.0)
    assert result["width_to_drop_ratio"] == 0.25
    assert result["state"] == "net_projection_adequate"
