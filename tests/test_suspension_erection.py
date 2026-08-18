"""Tests for suspension erection."""

from spanmark.suspension_erection import cable_spinning_time, deck_lifting_units


def test_cable_spinning_time() -> None:
    result = cable_spinning_time(
        total_wires=10_000,
        wires_per_trip=2,
        trip_hours=0.5,
    )
    assert result["spinning_trips"] == 5000.0
    assert result["spinning_days"] == 62.5


def test_deck_lifting_units() -> None:
    result = deck_lifting_units(
        deck_length_m=1000.0,
        unit_length_m=20.0,
        unit_weight_t=300.0,
        lifting_capacity_t=400.0,
    )
    assert result["lifting_units"] == 51
    assert result["state"] == "lifting_feasible"
