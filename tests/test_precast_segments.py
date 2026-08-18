"""Tests for precast segments."""

from spanmark.precast_segments import erection_cycle, segment_weight


def test_segment_weight() -> None:
    result = segment_weight(segment_length_m=3.0, cross_section_area_m2=8.0)
    assert result["segment_weight_t"] == 60.0
    assert result["state"] == "segment_large_crane_required"


def test_erection_cycle() -> None:
    result = erection_cycle(segment_count=50, cycle_hours_per_segment=5.0)
    assert result["working_days"] == 25.0
    assert result["segments_per_day"] == 2.0
