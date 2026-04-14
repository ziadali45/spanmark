"""Tests for fatigue detail life."""

from spanmark.fatigue_detail import fatigue_life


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
