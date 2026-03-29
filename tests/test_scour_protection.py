"""Tests for scour protection sizing."""

from spanmark.scour_protection import riprap_stone_size


def test_riprap_stone_size() -> None:
    result = riprap_stone_size(flow_velocity_ms=3.0, flow_depth_m=4.0)
    assert result["d50_m"] == 0.1924
    assert result["layer_thickness_m"] == 0.3848
    assert result["state"] == "riprap_stone_standard"


def test_riprap_stone_size_fast_flow() -> None:
    result = riprap_stone_size(flow_velocity_ms=6.0, flow_depth_m=4.0)
    assert result["d50_m"] > 0.5
    assert result["state"] == "riprap_stone_large"
