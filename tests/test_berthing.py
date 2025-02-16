"""Vessel berthing energy and fender screening."""

from __future__ import annotations

import pytest

from spanmark import berthing
from spanmark.errors import ValidationError

_BASE = {
    "displacement_t": 20_000.0,
    "approach_velocity_m_s": 0.15,
    "added_mass_factor": 1.8,
    "eccentricity_factor": 0.7,
    "abnormal_factor": 1.75,
    "fender_capacity_kj": 800.0,
    "fender_deflection_mm": 600.0,
    "rated_deflection_mm": 1_000.0,
    "reaction_kn": 1_200.0,
    "pier_capacity_kn": 2_000.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return berthing.berthing_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_berthing_energy() -> None:
    energy = berthing.berthing_energy_kj(
        displacement_t=20_000.0,
        approach_velocity_m_s=0.15,
        added_mass_factor=1.8,
        eccentricity_factor=0.7,
    )
    assert energy == 283.5


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["design_energy_kj"] == 496.125
    assert answer["state"] == "acceptable"
    assert _assess(fender_capacity_kj=400.0)["state"] == "fender_energy_exceeded"
    assert _assess(reaction_kn=2_500.0)["state"] == "pier_reaction_exceeded"
    assert _assess(fender_deflection_mm=900.0)["state"] == "deflection_reserve_low"


def test_berthing_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(eccentricity_factor=2.0)


_PANEL = {
    "reaction_kn": 2_000.0,
    "panel_area_m2": 10.0,
    "hull_pressure_limit_kpa": 300.0,
    "panel_thickness_mm": 40.0,
    "corrosion_loss_mm": 5.0,
    "chain_capacity_kn": 1_500.0,
}


def _panel(**overrides: float) -> dict[str, object]:
    return berthing.fender_panel_assessment(**{**_PANEL, **overrides})  # type: ignore[arg-type]


def test_fender_panel_states() -> None:
    answer = _panel()
    assert answer["hull_pressure_kpa"] == 200.0
    assert answer["state"] == "acceptable"
    assert _panel(corrosion_loss_mm=45.0)["state"] == "panel_corroded_through"
    assert _panel(panel_area_m2=5.0)["state"] == "hull_pressure_exceeded"
    assert _panel(chain_capacity_kn=800.0)["state"] == "chain_capacity_exceeded"
    assert _panel(corrosion_loss_mm=25.0)["state"] == "panel_section_loss_high"
    with pytest.raises(ValidationError):
        _panel(corrosion_loss_mm=-1.0)
