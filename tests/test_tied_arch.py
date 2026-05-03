"""Tests for tied arch tie elongation."""

from spanmark.tied_arch import tie_elongation


def test_tie_elongation() -> None:
    result = tie_elongation(
        tie_force_kn=20_000.0,
        tie_length_m=100.0,
        tie_area_mm2=100_000.0,
    )
    assert result["tie_stress_mpa"] == 200.0
    assert result["elongation_mm"] == 100.0
    assert result["state"] == "tie_ordinary"
