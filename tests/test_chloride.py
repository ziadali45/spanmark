"""Chloride screening values."""

from __future__ import annotations

import pytest

from spanmark import chloride
from spanmark.errors import ValidationError


def test_years_to_initiation() -> None:
    years = chloride.years_to_initiation
    assert years(cover_mm=50.0, diffusion_m2_s=5e-12, surface_pct=1.0) == 8.875
    assert years(cover_mm=75.0, diffusion_m2_s=2e-12, surface_pct=0.8) == 77.449
    assert years(cover_mm=50.0, diffusion_m2_s=5e-12, surface_pct=0.3) == 999.0


def test_assessment_states() -> None:
    reached = chloride.chloride_assessment(
        cover_mm=40.0,
        diffusion_m2_s=1e-11,
        surface_pct=1.5,
        age_years=20.0,
        design_life_years=100.0,
    )
    assert reached["state"] == "initiation_reached"
    within = chloride.chloride_assessment(
        cover_mm=75.0,
        diffusion_m2_s=2e-12,
        surface_pct=0.8,
        age_years=10.0,
        design_life_years=100.0,
    )
    assert within["state"] == "initiation_within_life"
    assert within["remaining_years"] == 67.449


def test_validation() -> None:
    with pytest.raises(ValidationError):
        chloride.years_to_initiation(cover_mm=0.0, diffusion_m2_s=5e-12, surface_pct=1.0)
