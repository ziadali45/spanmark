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
