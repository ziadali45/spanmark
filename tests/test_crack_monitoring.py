"""Tests for crack growth monitoring."""

from spanmark.crack_monitoring import CrackReading, growth_assessment


def test_growth_assessment_growing() -> None:
    readings = [
        CrackReading(day_offset=0, width_mm=0.30, temperature_c=10.0),
        CrackReading(day_offset=365, width_mm=0.85, temperature_c=10.0),
    ]
    result = growth_assessment(readings)
    assert result["corrected_growth_mm"] == 0.55
    assert result["state"] == "crack_growing_fast"


def test_growth_assessment_thermal_only() -> None:
    readings = [
        CrackReading(day_offset=0, width_mm=0.50, temperature_c=0.0),
        CrackReading(day_offset=180, width_mm=0.30, temperature_c=20.0),
    ]
    result = growth_assessment(readings)
    assert result["corrected_growth_mm"] == 0.0
    assert result["state"] == "crack_stable"
