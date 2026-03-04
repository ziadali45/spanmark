"""Seismic response: spectrum shape, shear, travel, ductility."""

from __future__ import annotations

import pytest

from spanmark import response


def test_spectrum_plateau_and_falloff() -> None:
    plateau = response.spectral_acceleration_g(
        peak_ground_acceleration_g=0.3, period_s=0.4, soil_factor=1.2
    )
    assert plateau == pytest.approx(0.9)
    long_period = response.spectral_acceleration_g(
        peak_ground_acceleration_g=0.3, period_s=2.4, soil_factor=1.2
    )
    assert long_period == pytest.approx(0.225)
    assert response.base_shear_kn(seismic_weight_kn=50_000.0, spectral_acceleration=0.9) == (
        pytest.approx(45_000.0)
    )


def test_displacement_ductility_and_isolation_period() -> None:
    displacement = response.displacement_demand_mm(spectral_acceleration=0.5, period_s=1.0)
    assert displacement == pytest.approx(124.3, abs=1.0)
    assert response.ductility_demand(displacement, 40.0) == pytest.approx(3.11, abs=0.05)
    period = response.isolated_period_s(mass_tonnes=5000.0, isolator_stiffness_kn_per_m=20_000.0)
    assert period == pytest.approx(3.14, abs=0.05)


def _assess(
    *, period_s: float = 0.8, yield_displacement_mm: float = 40.0, seat_width_mm: float = 600.0
) -> dict[str, object]:
    return response.seismic_assessment(
        peak_ground_acceleration_g=0.3,
        period_s=period_s,
        soil_factor=1.2,
        seismic_weight_kn=50_000.0,
        yield_displacement_mm=yield_displacement_mm,
        seat_width_mm=seat_width_mm,
    )


def test_seismic_assessment_states() -> None:
    assessed = _assess()
    assert assessed["state"] == "yielding_expected"
    assert _assess(seat_width_mm=80.0)["state"] == "unseating_risk"
    assert _assess(yield_displacement_mm=20.0)["state"] == "ductility_alert"
    assert _assess(period_s=0.3, yield_displacement_mm=80.0)["state"] == "elastic"


def test_damping_reduction_and_isolation() -> None:
    assert response.damping_reduction_factor(0.05) == 1.0
    assert response.damping_reduction_factor(0.2) == pytest.approx(0.5)
    result = response.isolation_assessment(
        mass_tonnes=5000.0,
        isolator_stiffness_kn_per_m=20_000.0,
        damping_ratio=0.2,
        peak_ground_acceleration_g=0.3,
        soil_factor=1.2,
        seismic_weight_kn=50_000.0,
        displacement_capacity_mm=400.0,
    )
    assert result["isolated_period_s"] > 2.0
    assert result["damped_spectral_acceleration_g"] < result["spectral_acceleration_g"]
    assert result["state"] in ("acceptable", "travel_exceeded")


def test_retrofit_benefit_expected_loss() -> None:
    # Damage share falls 0.75 to 0.15; a certain event in
    # the horizon (probability 1) on 100M replacement
    # avoids 60M against a 30M retrofit: ratio exactly 2.
    result = response.retrofit_benefit(
        ductility_before=5.0,
        ductility_after=2.0,
        unseating_share_before=0.15,
        unseating_share_after=0.0,
        retrofit_cost_cents=30_000_000,
        replacement_cents=100_000_000,
        annual_earthquake_probability=1.0,
        horizon_years=30.0,
    )
    assert result["damage_share_before"] == 0.75
    assert result["damage_share_after"] == 0.15
    assert result["expected_avoided_loss_cents"] == 60_000_000
    assert result["benefit_cost_ratio"] == 2.0
    assert result["state"] == "expected_benefit_covers_cost"


def test_post_event_readiness_priority_slow() -> None:
    result = response.post_event_readiness(
        bridges_in_hazard_zone=200,
        bridges_with_post_event_plan=180,
        inspection_teams_available=2,
        bridges_per_team_per_day=5.0,
        priority_routes_bridges=50,
    )
    assert result["days_to_clear_priority"] == 5.0
    assert result["state"] == "priority_routes_uncleared_after_three_days"


def test_exercise_realism_unclosed() -> None:
    result = response.exercise_realism(
        exercises_last_five_years=5,
        live_exercise_share=0.4,
        scenarios_beyond_design_share=0.2,
        findings_closed_share=0.3,
        mutual_aid_agreements=2,
    )
    assert result["findings_closed_share"] == 0.3
    assert result["state"] == "exercise_findings_unclosed_theatre"


def test_seat_width_adequacy() -> None:
    result = response.seat_width_adequacy(
        seat_width_mm=300.0,
        displacement_demand_mm=250.0,
        skew_degrees=45.0,
    )
    assert result["effective_demand_mm"] == 375.0
    assert result["state"] == "seat_width_insufficient_unseating_risk"


def test_restrainer_force() -> None:
    result = response.restrainer_force(
        deck_mass_t=1000.0,
        spectral_acceleration_g=0.4,
        restrainers=4,
    )
    assert result["force_per_restrainer_kn"] == 981.0
    assert result["state"] == "restrainer_demand_ordinary"


def test_ductility_capacity_check() -> None:
    result = response.ductility_capacity_check(
        displacement_demand_mm=240.0,
        yield_displacement_mm=40.0,
        ductility_capacity=5.0,
    )
    assert result["ductility_demand"] == 6.0
    assert result["state"] == "ductility_demand_exceeds_capacity"


def test_liquefaction_susceptibility() -> None:
    result = response.liquefaction_susceptibility(
        peak_ground_acceleration_g=0.4,
        groundwater_depth_m=1.0,
        fines_share=0.1,
    )
    assert result["susceptibility_index"] == 0.36
    assert result["state"] == "liquefaction_likely"
