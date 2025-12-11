"""Climate exposure: flood, heat, and freeze-thaw shifts."""

from __future__ import annotations

import pytest

from spanmark.climate import (
    adaptation_benefit,
    compound_event_exposure,
    design_storm_currency,
    flood_frequency_shift,
    freeze_thaw_exposure,
    gumbel_return_level,
    heat_expansion_margin,
    sea_level_freeboard,
)
from spanmark.errors import ValidationError


def test_flood_return_compresses() -> None:
    result = flood_frequency_shift(
        historic_return_years=100.0,
        rainfall_intensity_shift_pct=20.0,
        design_life_years=75.0,
        freeboard_m=1.0,
        stage_rise_per_pct_m=0.02,
    )
    assert result["effective_return_years"] == 69.4
    assert result["encounter_probability"] == 0.6631
    assert result["remaining_freeboard_m"] == 0.6
    assert result["state"] == "flood_likely_in_life"


def test_heat_movement_margin() -> None:
    result = heat_expansion_margin(
        span_length_m=120.0,
        historic_max_deck_c=45.0,
        warming_delta_c=4.0,
        joint_capacity_mm=80.0,
        restraint_share=0.3,
    )
    assert result["extra_movement_mm"] == 5.76
    assert result["future_max_deck_c"] == 49.0
    assert result["state"] == "acceptable"


def test_freeze_thaw_field_life() -> None:
    result = freeze_thaw_exposure(
        historic_cycles_per_year=40.0,
        cycle_shift_pct=25.0,
        deicing_salt_kg_m2_year=2.0,
        scaling_resistance_cycles=3_000.0,
    )
    assert result["future_cycles_per_year"] == 50.0
    assert result["field_life_years"] == 40.1


def test_gumbel_return_level_from_annual_maxima() -> None:
    result = gumbel_return_level(
        annual_maxima=[86.0, 92.0, 96.0, 99.0, 101.0, 104.0, 108.0, 114.0],
        return_years=100.0,
        design_life_years=75.0,
    )
    assert result["record_years"] == 8
    assert result["mean_annual_maximum"] == 100.0
    assert result["return_level"] == pytest.approx(127.91, abs=0.05)
    assert result["encounter_probability_in_life"] == pytest.approx(0.5294, abs=0.001)
    assert result["extrapolation_ratio"] == 12.5


def test_gumbel_short_record_rejected() -> None:
    with pytest.raises(ValidationError):
        gumbel_return_level(
            annual_maxima=[1.0, 2.0, 3.0],
            return_years=100.0,
            design_life_years=75.0,
        )


def test_adaptation_benefit_pays_back() -> None:
    # Avoided damage 500000 a year, undiscounted over ten
    # years against a 2,000,000 build: ratio 2.5, payback 4.
    result = adaptation_benefit(
        adaptation_cost_cents=2_000_000,
        expected_annual_damage_cents=1_000_000,
        damage_reduction_share=0.5,
        horizon_years=10,
        discount_pct=0.0,
    )
    assert result["present_benefit_cents"] == 5_000_000
    assert result["benefit_cost_ratio"] == 2.5
    assert result["payback_year"] == 4
    assert result["state"] == "adaptation_pays"


def test_adaptation_benefit_does_not_pay() -> None:
    result = adaptation_benefit(
        adaptation_cost_cents=20_000_000,
        expected_annual_damage_cents=1_000_000,
        damage_reduction_share=0.5,
        horizon_years=10,
        discount_pct=0.0,
    )
    assert result["payback_year"] is None
    assert result["state"] == "adaptation_does_not_pay"


def test_extreme_shift_rejected() -> None:
    with pytest.raises(ValidationError):
        flood_frequency_shift(
            historic_return_years=100.0,
            rainfall_intensity_shift_pct=150.0,
            design_life_years=75.0,
            freeboard_m=1.0,
            stage_rise_per_pct_m=0.02,
        )


def test_sea_level_freeboard_linear_rise() -> None:
    # Three millimetres of rise plus one of subsidence over
    # fifty years consumes 200 of 500 millimetres; the whole
    # freeboard lasts 125 years at that closing rate.
    result = sea_level_freeboard(
        freeboard_m=0.5,
        rise_rate_mm_per_year=3.0,
        acceleration_mm_per_year2=0.0,
        horizon_years=50,
        subsidence_mm_per_year=1.0,
    )
    assert result["rise_at_horizon_mm"] == 200.0
    assert result["remaining_freeboard_m"] == 0.3
    assert result["years_until_freeboard_gone"] == 125.0
    assert result["state"] == "freeboard_holds_at_horizon"


def test_sea_level_freeboard_exhausted() -> None:
    result = sea_level_freeboard(
        freeboard_m=0.2,
        rise_rate_mm_per_year=5.0,
        acceleration_mm_per_year2=0.1,
        horizon_years=50,
        subsidence_mm_per_year=0.0,
    )
    assert result["remaining_freeboard_m"] < 0.0
    assert result["state"] == "freeboard_exhausted_within_horizon"


def test_design_storm_currency_repeated_exceedances() -> None:
    result = design_storm_currency(
        design_return_period_years=100.0,
        years_since_hydrology_updated=15.0,
        observed_exceedances_last_decade=3,
        rainfall_intensity_change_pct=10.0,
        bridges_in_floodplain_share=0.4,
    )
    assert result["expected_exceedances_per_decade"] == 0.1
    assert result["exceedance_ratio"] == 30.0
    assert result["state"] == "design_storm_arriving_repeatedly_hydrology_stale"


def test_compound_event_correlated() -> None:
    result = compound_event_exposure(
        flood_return_years=100.0,
        storm_surge_return_years=100.0,
        correlation_share=0.8,
        bridges_exposed_to_both_share=0.4,
        design_assumes_independence_share=0.9,
    )
    assert result["joint_return_years"] == 124.7
    assert result["state"] == "design_independence_assumption_false"
