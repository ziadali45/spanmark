"""Tests for airport interface."""

from spanmark.airport_interface import jet_blast_load, obstacle_limitation


def test_obstacle_limitation() -> None:
    result = obstacle_limitation(structure_height_m=15.0, distance_from_runway_m=1000.0)
    assert result["surface_height_m"] == 20.0
    assert result["margin_m"] == 5.0


def test_jet_blast_load() -> None:
    result = jet_blast_load(distance_behind_aircraft_m=50.0, exposed_area_m2=10.0)
    assert result["blast_velocity_m_s"] == 40.0
    assert result["state"] == "jet_blast_material"
