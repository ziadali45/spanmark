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


def test_intervention_trigger() -> None:
    from spanmark.crack_monitoring import intervention_trigger

    result = intervention_trigger(
        current_width_mm=0.6,
        growth_rate_mm_per_year=0.2,
        limit_width_mm=1.0,
    )
    assert result["years_to_limit"] == 2.0
    assert result["projected_width_at_horizon_mm"] == 1.6
    assert result["state"] == "intervention_needed_within_horizon"
