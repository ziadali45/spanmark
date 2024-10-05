"""Steel corrosion: loss rates and remaining thickness."""

from __future__ import annotations

import pytest

from spanmark import corrosion
from spanmark.errors import ValidationError


def test_cumulative_loss_power_law() -> None:
    assert corrosion.cumulative_loss_um(environment="coastal", years=1.0) == 120.0
    # 120 * 10^0.65 = 535.9 um in ten years.
    assert corrosion.cumulative_loss_um(environment="coastal", years=10.0) == pytest.approx(
        535.9, abs=0.5
    )
    assert corrosion.cumulative_loss_um(environment="rural", years=0.0) == 0.0


def test_remaining_thickness_both_faces() -> None:
    remaining = corrosion.remaining_thickness_mm(
        original_thickness_mm=20.0, environment="coastal", years=10.0
    )
    assert remaining == pytest.approx(20.0 - 2.0 * 0.536, abs=0.01)
    with pytest.raises(ValidationError, match="environment must be one of"):
        corrosion.cumulative_loss_um(environment="space", years=5.0)


def test_years_to_thickness_and_assessment() -> None:
    years = corrosion.years_to_thickness(
        original_thickness_mm=20.0, minimum_thickness_mm=18.0, environment="coastal"
    )
    # 1000 um per face at 120 um first year: (1000/120)^(1/0.65).
    assert years == pytest.approx(26.1, abs=0.2)
    result = corrosion.corrosion_assessment(
        original_thickness_mm=20.0,
        minimum_thickness_mm=18.0,
        environment="coastal",
        years_exposed=10.0,
    )
    assert result["years_to_minimum"] == pytest.approx(years - 10.0, abs=0.01)
    assert result["capacity_ratio"] < 1.0
    assert result["state"] == "acceptable"
