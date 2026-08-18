"""Tests for geotechnical investigation."""

from spanmark.geotechnical_investigation import borehole_layout, characteristic_value


def test_borehole_layout() -> None:
    result = borehole_layout(
        structure_length_m=200.0,
        pier_count=3,
        borehole_depth_m=25.0,
        foundation_depth_m=10.0,
    )
    assert result["boreholes_required"] == 5
    assert result["state"] == "investigation_layout_adequate"


def test_characteristic_value() -> None:
    result = characteristic_value(test_results=[100.0, 110.0, 90.0])
    assert result["mean_value"] == 100.0
    assert result["characteristic_value"] < 100.0
