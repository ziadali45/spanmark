"""Tests for pier crossbeam moments."""

from spanmark.crossbeam import crossbeam_moment


def test_crossbeam_moment() -> None:
    result = crossbeam_moment(
        bearing_reactions_kn=[1000.0, 1000.0],
        bearing_positions_m=[2.0, 8.0],
        column_positions_m=[0.0, 10.0],
    )
    assert result["left_column_reaction_kn"] == 1000.0
    assert result["right_column_reaction_kn"] == 1000.0
    assert result["peak_moment_knm"] == 2000.0


def test_corbel_capacity() -> None:
    from spanmark.crossbeam import corbel_capacity

    result = corbel_capacity(
        corbel_depth_mm=1050.0,
        corbel_width_mm=600.0,
        concrete_strength_mpa=40.0,
        shear_span_mm=500.0,
    )
    assert result["shear_span_ratio"] == 0.5
    assert result["vertical_capacity_kn"] == 6400.0
    assert result["state"] == "corbel_strut_action"
