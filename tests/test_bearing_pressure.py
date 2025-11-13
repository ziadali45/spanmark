"""Bearing pressure screening values."""

from __future__ import annotations

import pytest

from spanmark import bearing_pressure
from spanmark.errors import ValidationError


def test_assessment_states() -> None:
    sound = bearing_pressure.bearing_pressure_assessment(
        vertical_load_kn=8_000.0,
        moment_knm=4_000.0,
        footing_width_m=8.0,
        footing_length_m=10.0,
        allowable_kpa=300.0,
    )
    assert sound["state"] == "acceptable"
    assert sound["peak_pressure_kpa"] == 137.5
    uplift = bearing_pressure.bearing_pressure_assessment(
        vertical_load_kn=8_000.0,
        moment_knm=20_000.0,
        footing_width_m=8.0,
        footing_length_m=10.0,
        allowable_kpa=300.0,
    )
    assert uplift["state"] == "footing_uplift"
    assert uplift["minimum_pressure_kpa"] == -87.5


def test_validation() -> None:
    with pytest.raises(ValidationError):
        bearing_pressure.bearing_pressure_assessment(
            vertical_load_kn=0.0,
            moment_knm=4_000.0,
            footing_width_m=8.0,
            footing_length_m=10.0,
            allowable_kpa=300.0,
        )


def test_footing_settlement_workable() -> None:
    result = bearing_pressure.footing_settlement(
        contact_pressure_kpa=200.0,
        soil_modulus_mpa=20.0,
        compressible_layer_m=5.0,
        allowable_settlement_mm=75.0,
        differential_share=0.4,
    )
    assert result["settlement_mm"] == 50.0
    assert result["differential_settlement_mm"] == 20.0
    assert result["settlement_utilisation"] == 0.6667
    assert result["state"] == "settlement_workable"


def test_footing_settlement_beyond_allowable() -> None:
    result = bearing_pressure.footing_settlement(
        contact_pressure_kpa=300.0,
        soil_modulus_mpa=10.0,
        compressible_layer_m=5.0,
        allowable_settlement_mm=75.0,
        differential_share=0.2,
    )
    assert result["settlement_mm"] == 150.0
    assert result["state"] == "settlement_beyond_allowable"


def test_footing_settlement_validation() -> None:
    with pytest.raises(ValidationError):
        bearing_pressure.footing_settlement(
            contact_pressure_kpa=200.0,
            soil_modulus_mpa=0.0,
            compressible_layer_m=5.0,
            allowable_settlement_mm=75.0,
            differential_share=0.4,
        )
