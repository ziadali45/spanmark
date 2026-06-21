"""Digital twins: model fidelity and data freshness.

A digital twin is only as good as its calibration.
Sensor coverage, update latency, and model error
state decision trust.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def twin_fidelity(
    *,
    sensor_coverage_share: float,
    model_error_share: float,
    data_age_hours: float,
) -> dict[str, Any]:
    """Digital twin fidelity score for decisions.

    Coverage, calibration error, and freshness
    combine; stale or uncalibrated twins mislead
    with false precision.
    """
    for value in (sensor_coverage_share, model_error_share):
        if not 0.0 <= value <= 1.0:
            from spanmark.errors import ValidationError

            raise ValidationError("shares must be in [0, 1]")
    require_nonnegative_fields(data_age_hours=data_age_hours)
    freshness = 1.0 / (1.0 + data_age_hours / 24.0)
    score = sensor_coverage_share * (1.0 - model_error_share) * freshness
    if score > 0.7:
        state = "twin_decision_grade"
    elif score > 0.4:
        state = "twin_indicative_only"
    else:
        state = "twin_not_trustworthy"
    return {
        "state": state,
        "fidelity_score": round(score, 4),
        "freshness_factor": round(freshness, 4),
    }


def sensor_network_cost(
    *,
    sensor_count: int,
    unit_cost: float,
    annual_data_cost_per_sensor: float,
    years: float = 10.0,
) -> dict[str, Any]:
    """Whole-life cost of a structural sensor network.

    Data platform costs overtake hardware within
    years; total states monitoring affordability.
    """
    require_positive_fields(
        sensor_count=float(sensor_count),
        unit_cost=unit_cost,
        years=years,
    )
    require_nonnegative_fields(annual_data_cost_per_sensor=annual_data_cost_per_sensor)
    capital = sensor_count * unit_cost
    operating = sensor_count * annual_data_cost_per_sensor * years
    total = capital + operating
    return {
        "state": "sensor_network_costed",
        "capital_cost": round(capital, 4),
        "operating_cost": round(operating, 4),
        "whole_life_cost": round(total, 4),
    }
