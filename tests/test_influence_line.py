"""Tests for influence line placement."""

from spanmark.influence_line import Axle, moment_ordinate, worst_moment_placement


def test_moment_ordinate_midspan() -> None:
    assert moment_ordinate(span_m=20.0, section_m=10.0, load_position_m=10.0) == 5.0
    assert moment_ordinate(span_m=20.0, section_m=10.0, load_position_m=0.0) == 0.0


def test_worst_moment_placement() -> None:
    result = worst_moment_placement(
        span_m=20.0,
        section_m=10.0,
        axles=[Axle(load_kn=100.0, offset_m=0.0), Axle(load_kn=100.0, offset_m=4.0)],
    )
    assert result["max_moment_knm"] == 800.0
    assert result["axles_on_span"] == 2


def test_shear_envelope() -> None:
    from spanmark.influence_line import shear_envelope

    result = shear_envelope(
        span_m=20.0,
        axles=[Axle(load_kn=100.0, offset_m=0.0)],
        sections=4,
    )
    assert result["peak_shear_kn"] == 100.0
    assert len(result["section_shears_kn"]) == 5
