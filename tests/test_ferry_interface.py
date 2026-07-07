"""Tests for ferry interface."""

from spanmark.ferry_interface import berthing_energy, linkspan_gradient


def test_linkspan_gradient() -> None:
    result = linkspan_gradient(
        linkspan_length_m=50.0,
        tidal_range_m=6.0,
        ferry_deck_height_m=5.0,
        shore_height_m=5.0,
    )
    assert result["maximum_gradient_share"] == 0.06
    assert result["state"] == "linkspan_gradient_acceptable"


def test_berthing_energy() -> None:
    result = berthing_energy(vessel_displacement_t=10_000.0, approach_velocity_m_s=0.5)
    assert result["berthing_energy_kj"] == 1250.0
    assert result["design_energy_kj"] == 1250.0
