"""Tests for seismic retrofit checks."""

from spanmark.seismic_retrofit import column_ductility, seat_width_check


def test_seat_width_check() -> None:
    result = seat_width_check(seat_width_mm=600.0, span_m=30.0, pier_height_m=10.0)
    assert result["required_seat_mm"] == 318.0
    assert result["state"] == "seat_width_adequate"


def test_column_ductility() -> None:
    result = column_ductility(
        yield_displacement_mm=20.0,
        ultimate_displacement_mm=120.0,
        demand_displacement_mm=80.0,
    )
    assert result["ductility_supply"] == 6.0
    assert result["ductility_demand"] == 4.0
    assert result["state"] == "ductility_adequate"
