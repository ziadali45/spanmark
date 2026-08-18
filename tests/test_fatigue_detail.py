"""Tests for fatigue detail life."""

import pytest

from spanmark.errors import ValidationError
from spanmark.fatigue_detail import fatigue_life, spectrum_damage


def test_fatigue_life() -> None:
    result = fatigue_life(
        detail_type="transverse_weld",
        stress_range_mpa=40.0,
        cycles_per_year=200_000,
    )
    assert result["cycles_to_failure"] == 16_000_000
    assert result["years_to_failure"] == 80.0
    assert result["state"] == "fatigue_life_ample"


def test_fatigue_life_short() -> None:
    result = fatigue_life(
        detail_type="cover_plate_end",
        stress_range_mpa=50.0,
        cycles_per_year=200_000,
    )
    assert result["years_to_failure"] == 10.0
    assert result["state"] == "fatigue_life_short_detail_improvement_needed"


def test_spectrum_damage() -> None:
    from spanmark.fatigue_detail import spectrum_damage

    result = spectrum_damage(
        detail_type="transverse_weld",
        stress_blocks=[(80.0, 500_000), (40.0, 4_000_000)],
    )
    assert result["miner_damage"] == 0.5
    assert result["dominant_block_share"] == 0.5
    assert result["state"] == "spectrum_damage_half_consumed"


def test_fatigue_life_bands_and_validation() -> None:
    within = fatigue_life(
        detail_type="transverse_weld", stress_range_mpa=50.0, cycles_per_year=200_000
    )
    assert within["cycles_to_failure"] == 8_192_000
    assert within["years_to_failure"] == 40.96
    assert within["state"] == "fatigue_life_within_design_horizon"
    with pytest.raises(ValidationError, match="unknown detail type"):
        fatigue_life(detail_type="rivet", stress_range_mpa=50.0, cycles_per_year=200_000)
    with pytest.raises(ValidationError, match="cycles per year"):
        fatigue_life(detail_type="transverse_weld", stress_range_mpa=50.0, cycles_per_year=0)


def test_spectrum_damage_bands_and_validation() -> None:
    exhausted = spectrum_damage(detail_type="transverse_weld", stress_blocks=[(80.0, 2_000_000)])
    assert exhausted["miner_damage"] == 1.0
    assert exhausted["remaining_life_share"] == 0.0
    assert exhausted["state"] == "spectrum_damage_exhausts_detail"
    tolerable = spectrum_damage(detail_type="transverse_weld", stress_blocks=[(40.0, 1_000_000)])
    assert tolerable["miner_damage"] == 0.0625
    assert tolerable["state"] == "spectrum_damage_tolerable"
    with pytest.raises(ValidationError, match="unknown detail type"):
        spectrum_damage(detail_type="rivet", stress_blocks=[(40.0, 1)])
    with pytest.raises(ValidationError, match="must not be empty"):
        spectrum_damage(detail_type="transverse_weld", stress_blocks=[])
    with pytest.raises(ValidationError, match="positive stress"):
        spectrum_damage(detail_type="transverse_weld", stress_blocks=[(0.0, 10)])
