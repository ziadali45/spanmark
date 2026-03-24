"""Tests for noise barrier insertion loss."""

from spanmark.noise_barrier import insertion_loss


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
