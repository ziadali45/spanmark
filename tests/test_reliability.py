"""Reliability: Weibull failure and redundancy benefit."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.reliability import (
    common_cause_exposure,
    girder_line_survival,
    inspection_interval,
    redundancy_benefit,
    remaining_life_quantile,
    weibull_failure_probability,
)


def test_conditional_failure_probability() -> None:
    result = weibull_failure_probability(
        age_years=60.0,
        characteristic_life_years=100.0,
        shape=2.0,
        horizon_years=10.0,
    )
    assert result["survival_to_date"] == 0.6977
    assert result["failure_probability"] == 0.1219
    assert result["annual_hazard"] == 0.012
    assert result["state"] == "failure_credible"


def test_redundancy_with_correlation() -> None:
    result = redundancy_benefit(
        single_path_failure_probability=0.01,
        paths=2,
        correlation_share=0.2,
    )
    assert result["system_failure_probability"] == 0.002064
    assert result["improvement_factor"] == 4.85


def test_independent_paths_multiply() -> None:
    result = redundancy_benefit(
        single_path_failure_probability=0.01,
        paths=2,
        correlation_share=0.0,
    )
    assert result["system_failure_probability"] == 0.0001
    assert result["improvement_factor"] == 100.0


def test_girder_lines_tolerate_two_losses() -> None:
    result = girder_line_survival(
        girder_lines=5,
        lines_required=3,
        line_failure_probability=0.1,
    )
    assert result["spare_lines"] == 2
    assert result["system_survival_probability"] == 0.99144
    assert result["system_failure_probability"] == 0.00856
    assert result["state"] == "load_path_redundancy_present"


def test_two_girder_bridge_is_fracture_critical() -> None:
    result = girder_line_survival(
        girder_lines=2,
        lines_required=2,
        line_failure_probability=0.1,
    )
    assert result["system_survival_probability"] == 0.81
    assert result["state"] == "fracture_critical_no_spare_line"
    with pytest.raises(ValidationError):
        girder_line_survival(
            girder_lines=2,
            lines_required=3,
            line_failure_probability=0.1,
        )


def test_inspection_interval_square_root_rule() -> None:
    # Exposure rate 0.01 * 10M = 100000 a year; optimal
    # interval sqrt(2 * 100000 / 100000) = sqrt(2) years.
    result = inspection_interval(
        defect_arrival_rate_per_year=0.01,
        inspection_cost_cents=100_000,
        failure_cost_cents=10_000_000,
        detection_share=1.0,
        current_interval_years=2.0,
    )
    assert result["optimal_interval_years"] == 1.414
    assert result["optimal_annual_cost_cents"] == 141_421
    assert result["current_annual_cost_cents"] == 150_000
    assert result["state"] == "current_interval_near_optimal"


def test_inspection_interval_too_long() -> None:
    result = inspection_interval(
        defect_arrival_rate_per_year=0.01,
        inspection_cost_cents=100_000,
        failure_cost_cents=10_000_000,
        detection_share=1.0,
        current_interval_years=6.0,
    )
    assert result["state"] == "current_interval_too_long"


def test_probability_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        redundancy_benefit(
            single_path_failure_probability=1.5,
            paths=2,
            correlation_share=0.0,
        )


def test_remaining_life_quantile_exponential_median() -> None:
    # Shape one is memoryless: the median remaining life is
    # 100 * ln(2) = 69.31 years at any age.
    result = remaining_life_quantile(
        age_years=50.0,
        characteristic_life_years=100.0,
        shape=1.0,
        target_failure_probability=0.5,
    )
    assert result["remaining_years_to_target"] == 69.31
    assert result["age_at_target_years"] == 119.31
    assert result["state"] == "quantile_beyond_planning_horizon"


def test_remaining_life_quantile_rejects_certainty() -> None:
    with pytest.raises(ValidationError):
        remaining_life_quantile(
            age_years=10.0,
            characteristic_life_years=100.0,
            shape=2.0,
            target_failure_probability=1.0,
        )


def test_common_cause_exposure_shared() -> None:
    result = common_cause_exposure(
        redundant_elements=3,
        shared_environment_share=1.0,
        shared_material_batch_share=1.0,
        inspection_method_same_share=1.0,
        independent_failure_probability=0.01,
    )
    assert result["beta_factor"] == 1.0
    assert result["state"] == "redundancy_mostly_common_cause"


def test_proof_load_value() -> None:
    from spanmark.reliability import proof_load_value

    result = proof_load_value(
        prior_failure_share=0.04,
        proof_load_factor=2.0,
        test_cost_cents=1_000_000,
        failure_cost_cents=1_000_000_000,
    )
    assert result["posterior_failure_share"] == 0.01
    assert result["state"] == "proof_load_pays"


def test_fatigue_life_fraction() -> None:
    from spanmark.reliability import fatigue_life_fraction

    result = fatigue_life_fraction(
        cycles_applied=600_000,
        cycles_to_failure=1_000_000,
        stress_range_mpa=80.0,
        fatigue_limit_mpa=50.0,
    )
    assert result["damage_fraction"] == 0.6
    assert result["state"] == "half_fatigue_life_consumed"


def test_series_system_reliability() -> None:
    from spanmark.reliability import series_system_reliability

    result = series_system_reliability(
        component_reliability_share=0.99,
        components=20,
    )
    assert result["system_reliability"] == 0.817907
    assert result["state"] == "series_system_fragile"


def test_parallel_system_reliability() -> None:
    from spanmark.reliability import parallel_system_reliability

    result = parallel_system_reliability(
        component_reliability_share=0.9,
        components=3,
    )
    assert result["system_reliability"] == 0.999
    assert result["state"] == "parallel_system_reliable"
