"""Consolidation screening values."""

from __future__ import annotations

import pytest

from spanmark import consolidation
from spanmark.errors import ValidationError

_BASE = {
    "layer_thickness_m": 8.0,
    "compression_index": 0.4,
    "void_ratio": 1.2,
    "stress_increase_kpa": 80.0,
    "initial_stress_kpa": 60.0,
    "drainage_path_m": 4.0,
    "coefficient_m2_year": 2.0,
    "design_life_years": 50.0,
}


def test_settlement_and_time() -> None:
    settlement = consolidation.final_settlement_mm
    assert (
        settlement(
            layer_thickness_m=8.0,
            compression_index=0.4,
            void_ratio=1.2,
            stress_increase_kpa=80.0,
            initial_stress_kpa=60.0,
        )
        == 535.24
    )
    years = consolidation.years_to_ninety_percent
    assert years(drainage_path_m=4.0, coefficient_m2_year=2.0) == 6.784


def test_assessment_states() -> None:
    severe = consolidation.consolidation_assessment(**_BASE)
    assert severe["state"] == "settlement_during_life"
    mild = consolidation.consolidation_assessment(
        **{
            **_BASE,
            "layer_thickness_m": 2.0,
            "compression_index": 0.15,
            "void_ratio": 0.8,
            "stress_increase_kpa": 40.0,
            "initial_stress_kpa": 80.0,
            "drainage_path_m": 1.0,
            "coefficient_m2_year": 5.0,
        }
    )
    assert mild["state"] == "acceptable"
    assert mild["final_settlement_mm"] == 29.35


def test_validation() -> None:
    with pytest.raises(ValidationError):
        consolidation.years_to_ninety_percent(drainage_path_m=0.0, coefficient_m2_year=2.0)
