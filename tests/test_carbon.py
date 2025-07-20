"""Embodied carbon: intervention totals and payback."""

from __future__ import annotations

import pytest

from spanmark.carbon import carbon_payback, intervention_carbon
from spanmark.errors import ValidationError


def test_intervention_total_and_rate() -> None:
    result = intervention_carbon(
        concrete_m3=40.0,
        steel_t=8.0,
        asphalt_t=60.0,
        haulage_t_km=9_000.0,
        plant_days=12,
        life_years=30.0,
    )
    assert result["materials_kg"] == 33_300.0
    assert result["transport_kg"] == 810.0
    assert result["plant_kg"] == 5_040.0
    assert result["total_kg"] == 39_150.0
    assert result["annualised_kg"] == 1_305.0
    assert result["state"] == "acceptable"


def test_payback_within_life() -> None:
    result = carbon_payback(intervention_kg=40_230.0, avoided_kg_per_year=3_000.0, life_years=30.0)
    assert result["payback_years"] == 13.41
    assert result["net_kg"] == 49_770.0
    assert result["state"] == "acceptable"


def test_never_pays_back() -> None:
    result = carbon_payback(intervention_kg=90_000.0, avoided_kg_per_year=2_000.0, life_years=30.0)
    assert result["payback_years"] == 45.0
    assert result["net_kg"] == -30_000.0
    assert result["state"] == "never_pays_back"


def test_payback_with_decaying_avoided_carbon() -> None:
    result = carbon_payback(
        intervention_kg=15_000.0,
        avoided_kg_per_year=3_000.0,
        life_years=30.0,
        avoided_decay_pct_per_year=10.0,
    )
    assert result["avoided_ceiling_kg"] == 30_000.0
    assert result["payback_years"] == 6.93
    assert result["lifetime_avoided_kg"] == 28_506.4
    assert result["net_kg"] == 13_506.4


def test_payback_above_decay_ceiling_never_arrives() -> None:
    result = carbon_payback(
        intervention_kg=40_000.0,
        avoided_kg_per_year=3_000.0,
        life_years=30.0,
        avoided_decay_pct_per_year=10.0,
    )
    assert result["payback_years"] is None
    assert result["state"] == "never_pays_back"


def test_negative_material_rejected() -> None:
    with pytest.raises(ValidationError):
        intervention_carbon(
            concrete_m3=-1.0,
            steel_t=0.0,
            asphalt_t=0.0,
            haulage_t_km=0.0,
            plant_days=0,
            life_years=30.0,
        )
