"""Tests for masonry arches."""

from spanmark.masonry_arch import arch_thrust_line, spandrel_wall_pressure


def test_arch_thrust_line() -> None:
    result = arch_thrust_line(
        span_m=10.0,
        rise_m=2.5,
        uniform_load_kn_per_m=40.0,
        ring_thickness_m=0.9,
    )
    assert result["horizontal_thrust_kn"] == 200.0
    assert result["state"] == "thrust_line_within_middle_third"


def test_spandrel_wall_pressure() -> None:
    result = spandrel_wall_pressure(fill_depth_m=3.0)
    assert result["max_pressure_kpa"] == 17.82
    assert result["state"] == "spandrel_pressure_moderate"
