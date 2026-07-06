"""Tests for arch erection."""

from spanmark.arch_erection import arch_closure_gap, temporary_stay_force


def test_temporary_stay_force() -> None:
    result = temporary_stay_force(
        arch_segment_weight_t=50.0,
        stay_angle_degrees=30.0,
        cantilever_length_m=40.0,
        anchor_distance_m=40.0,
    )
    assert result["stay_force_t"] == 100.0


def test_arch_closure_gap() -> None:
    result = arch_closure_gap(span_m=200.0, temperature_change_c=10.0)
    assert result["gap_change_mm"] == 24.0
    assert result["state"] == "closure_gap_material_time_pour"
