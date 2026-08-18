"""Tests for railway interface checks."""

from spanmark.railway_interface import derailment_containment, structure_gauge_clearance


def test_structure_gauge_clearance() -> None:
    result = structure_gauge_clearance(soffit_height_m=106.0, rail_level_m=100.0)
    assert result["available_clearance_m"] == 6.0
    assert result["state"] == "clearance_adequate"


def test_derailment_containment() -> None:
    result = derailment_containment(
        parapet_height_m=1.3,
        containment_load_kn_per_m=80.0,
        design_speed_kmh=200.0,
    )
    assert result["required_load_kn_per_m"] == 100.0
    assert result["state"] == "containment_load_capacity_short"
