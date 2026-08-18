"""Tests for crack growth monitoring."""

import pytest

from spanmark.crack_monitoring import CrackReading, growth_assessment, intervention_trigger
from spanmark.errors import ValidationError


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
    result = intervention_trigger(
        current_width_mm=0.6,
        growth_rate_mm_per_year=0.2,
        limit_width_mm=1.0,
    )
    assert result["years_to_limit"] == 2.0
    assert result["projected_width_at_horizon_mm"] == 1.6
    assert result["state"] == "intervention_needed_within_horizon"


def test_growth_assessment_bands() -> None:
    slowly = growth_assessment(
        [
            CrackReading(day_offset=0, width_mm=0.30, temperature_c=10.0),
            CrackReading(day_offset=365, width_mm=0.50, temperature_c=10.0),
        ]
    )
    assert slowly["growth_rate_mm_per_year"] == 0.2
    assert slowly["state"] == "crack_growing_slowly"
    closing = growth_assessment(
        [
            CrackReading(day_offset=0, width_mm=0.50, temperature_c=10.0),
            CrackReading(day_offset=365, width_mm=0.30, temperature_c=10.0),
        ]
    )
    assert closing["corrected_growth_mm"] == -0.2
    assert closing["state"] == "crack_closing"


def test_growth_assessment_errors() -> None:
    with pytest.raises(ValidationError, match=r"temperature outside"):
        CrackReading(day_offset=0, width_mm=0.3, temperature_c=70.0)
    with pytest.raises(ValidationError, match="at least two readings"):
        growth_assessment([CrackReading(day_offset=0, width_mm=0.3, temperature_c=10.0)])
    pair = [
        CrackReading(day_offset=0, width_mm=0.3, temperature_c=10.0),
        CrackReading(day_offset=365, width_mm=0.4, temperature_c=10.0),
    ]
    with pytest.raises(ValidationError, match="thermal coefficient"):
        growth_assessment(pair, thermal_coefficient_mm_per_c=-0.01)
    same_day = [
        CrackReading(day_offset=0, width_mm=0.3, temperature_c=10.0),
        CrackReading(day_offset=0, width_mm=0.4, temperature_c=10.0),
    ]
    with pytest.raises(ValidationError, match="span at least one day"):
        growth_assessment(same_day)


def test_intervention_trigger_bands() -> None:
    beyond = intervention_trigger(
        current_width_mm=1.2, growth_rate_mm_per_year=0.2, limit_width_mm=1.0
    )
    assert beyond["years_to_limit"] == 0.0
    assert beyond["projected_width_at_horizon_mm"] == 2.2
    assert beyond["state"] == "crack_beyond_intervention_limit"
    still = intervention_trigger(
        current_width_mm=0.6, growth_rate_mm_per_year=0.0, limit_width_mm=1.0
    )
    assert still["years_to_limit"] is None
    assert still["projected_width_at_horizon_mm"] == 0.6
    assert still["state"] == "crack_not_growing_toward_limit"
    next_programme = intervention_trigger(
        current_width_mm=0.6, growth_rate_mm_per_year=0.05, limit_width_mm=1.0
    )
    assert next_programme["years_to_limit"] == 8.0
    assert next_programme["state"] == "intervention_needed_next_programme"
    distant = intervention_trigger(
        current_width_mm=0.6, growth_rate_mm_per_year=0.02, limit_width_mm=1.0
    )
    assert distant["years_to_limit"] == 20.0
    assert distant["projected_width_at_horizon_mm"] == 0.7
    assert distant["state"] == "intervention_distant_monitor"
