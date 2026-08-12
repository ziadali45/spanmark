"""Tests for noise barrier insertion loss."""

import pytest

from spanmark.errors import ValidationError
from spanmark.noise_barrier import barrier_wind_load, insertion_loss


def test_insertion_loss_substantial() -> None:
    result = insertion_loss(
        barrier_height_m=4.0,
        source_height_m=0.5,
        receiver_distance_m=30.0,
        barrier_distance_from_source_m=5.0,
    )
    assert result["path_difference_m"] > 0.5
    assert result["insertion_loss_db"] > 10.0
    assert result["state"] == "barrier_reduction_substantial"


def test_insertion_loss_no_line_of_sight_break() -> None:
    result = insertion_loss(
        barrier_height_m=1.0,
        source_height_m=0.5,
        receiver_distance_m=30.0,
        barrier_distance_from_source_m=25.0,
    )
    assert result["insertion_loss_db"] == 5.479
    assert result["state"] == "barrier_reduction_noticeable"


def test_barrier_wind_load() -> None:
    result = barrier_wind_load(
        barrier_height_m=4.0,
        post_spacing_m=2.0,
        design_wind_speed_ms=40.0,
        post_capacity_knm=20.0,
    )
    assert result["wind_pressure_kpa"] == 0.9808
    assert result["base_moment_knm"] == 15.6928
    assert result["state"] == "barrier_post_wind_adequate"


def test_insertion_loss_marginal_and_error() -> None:
    marginal = insertion_loss(
        barrier_height_m=0.6,
        source_height_m=0.5,
        receiver_distance_m=30.0,
        barrier_distance_from_source_m=5.0,
    )
    assert marginal["insertion_loss_db"] < 5.0
    assert marginal["state"] == "barrier_reduction_marginal"
    with pytest.raises(ValidationError, match="between source and receiver"):
        insertion_loss(
            barrier_height_m=4.0,
            source_height_m=0.5,
            receiver_distance_m=30.0,
            barrier_distance_from_source_m=30.0,
        )


def test_barrier_wind_load_bands() -> None:
    overstressed = barrier_wind_load(
        barrier_height_m=4.0, post_spacing_m=2.0, design_wind_speed_ms=40.0, post_capacity_knm=10.0
    )
    assert overstressed["utilisation"] == 1.5693
    assert overstressed["state"] == "barrier_post_overstressed_in_wind"
    thin = barrier_wind_load(
        barrier_height_m=4.0, post_spacing_m=2.0, design_wind_speed_ms=40.0, post_capacity_knm=17.0
    )
    assert thin["utilisation"] == 0.9231
    assert thin["state"] == "barrier_post_wind_margin_thin"
