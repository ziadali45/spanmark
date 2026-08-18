"""Tests for pier crossbeam moments."""

import pytest

from spanmark.crossbeam import corbel_capacity, crossbeam_moment
from spanmark.errors import ValidationError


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
    result = corbel_capacity(
        corbel_depth_mm=1050.0,
        corbel_width_mm=600.0,
        concrete_strength_mpa=40.0,
        shear_span_mm=500.0,
    )
    assert result["shear_span_ratio"] == 0.5
    assert result["vertical_capacity_kn"] == 6400.0
    assert result["state"] == "corbel_strut_action"


def test_crossbeam_overhang_and_errors() -> None:
    overhang = crossbeam_moment(
        bearing_reactions_kn=[1000.0],
        bearing_positions_m=[12.0],
        column_positions_m=[0.0, 10.0],
    )
    assert overhang["left_column_reaction_kn"] == -200.0
    assert overhang["right_column_reaction_kn"] == 1200.0
    assert overhang["peak_moment_knm"] == -2000.0
    with pytest.raises(ValidationError, match="must pair up"):
        crossbeam_moment(
            bearing_reactions_kn=[1000.0],
            bearing_positions_m=[2.0, 8.0],
            column_positions_m=[0.0, 10.0],
        )
    with pytest.raises(ValidationError, match="at least two columns"):
        crossbeam_moment(
            bearing_reactions_kn=[1000.0],
            bearing_positions_m=[2.0],
            column_positions_m=[0.0],
        )


def test_corbel_bands() -> None:
    beam = corbel_capacity(
        corbel_depth_mm=1050.0,
        corbel_width_mm=600.0,
        concrete_strength_mpa=40.0,
        shear_span_mm=1500.0,
    )
    assert beam["shear_span_ratio"] == 1.5
    assert beam["vertical_capacity_kn"] == 3840.0
    assert beam["state"] == "corbel_behaves_as_beam"
    transitional = corbel_capacity(
        corbel_depth_mm=1050.0,
        corbel_width_mm=600.0,
        concrete_strength_mpa=40.0,
        shear_span_mm=800.0,
    )
    assert transitional["shear_span_ratio"] == 0.8
    assert transitional["state"] == "corbel_transitional"
