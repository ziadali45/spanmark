"""Component trends: fit, projection, and insufficient data."""

from __future__ import annotations

import pytest

from spanmark import access, bearings, coatings, joints, tide_gauges, trends
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def test_least_squares_exact_line() -> None:
    slope, intercept, rmse = trends.least_squares([(0.0, 1.0), (10.0, 3.0), (20.0, 5.0)])
    assert slope == 0.2
    assert intercept == 1.0
    assert rmse == 0.0


def test_robust_trend_exact_slope() -> None:
    result = trends.robust_trend(
        [
            ("2021-01-01", 0.0),
            ("2021-04-11", 1.0),
            ("2021-07-20", 2.0),
            ("2021-10-28", 3.0),
        ]
    )
    assert result["span_days"] == 300
    assert result["theil_sen_slope_per_year"] == 3.6525
    assert result["least_squares_slope_per_year"] == 3.6525
    assert result["fitted_latest"] == 3.0
    assert result["rising_pair_share"] == 1.0
    assert result["outlier_suspected"] is False


def test_robust_trend_flags_outlier_drag() -> None:
    result = trends.robust_trend(
        [
            ("2021-01-01", 0.0),
            ("2021-04-11", 1.0),
            ("2021-07-20", 2.0),
            ("2021-10-28", 30.0),
        ]
    )
    assert result["theil_sen_slope_per_year"] == 20.0888
    assert result["least_squares_slope_per_year"] > result["theil_sen_slope_per_year"]
    assert result["outlier_suspected"] is True


def _coating(store: Store, bridge_id: int) -> int:
    row = coatings.register_coating(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="C1",
        zone="girder",
        system="galvanised",
        applied_on="2015-01-01",
        expected_life_years=20,
        area_m2=100.0,
        dry_film_um=200,
        condition=7,
    )
    return int(row["id"])


def _breakdown(store: Store, coating_id: int, on: str, pct: float) -> None:
    coatings.record_breakdown(
        store,
        actor=ACTOR,
        coating_id=coating_id,
        measured_on=on,
        breakdown_pct=pct,
        measured_by="sam",
    )


def test_coating_trend_projects_alert_crossing(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    coating_id = _coating(store, bridge_id)
    _breakdown(store, coating_id, "2024-01-01", 1.0)
    _breakdown(store, coating_id, "2025-01-01", 2.0)
    _breakdown(store, coating_id, "2026-01-01", 3.0)
    result = trends.component_trend(store, "coating", coating_id)
    assert result["state"] == "approaching"
    assert result["readings"] == 3
    assert result["threshold"] == 5.0
    assert result["latest_value"] == 3.0
    # 1 pct per year from 3.0 at 2026-01-01 reaches 5.0 two years on;
    # the fitted line over leap-spaced readings crosses 2028-01-03.
    assert result["crossing_on"] == "2028-01-03"
    assert result["slope_per_year"] == pytest.approx(1.0, abs=0.01)


def test_short_series_is_insufficient_not_fitted(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    coating_id = _coating(store, bridge_id)
    _breakdown(store, coating_id, "2026-01-01", 1.0)
    _breakdown(store, coating_id, "2026-06-01", 2.0)
    result = trends.component_trend(store, "coating", coating_id)
    assert result["state"] == "insufficient_data"
    assert result["crossing_on"] is None
    assert result["slope_per_year"] is None


def test_bearing_trend_fits_offset_magnitude(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    bearing = bearings.register_bearing(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="B1",
        location="pier 1",
        bearing_type="pot",
        installed_on="2010-01-01",
        design_life_years=30,
        vertical_capacity_kn=5000.0,
        condition=7,
    )
    bearing_id = int(bearing["id"])
    for on, offset in (("2024-01-01", -5.0), ("2025-01-01", -15.0), ("2026-01-01", -26.0)):
        bearings.record_offset(
            store,
            actor=ACTOR,
            bearing_id=bearing_id,
            measured_on=on,
            offset_mm=offset,
            rotation_mrad=0.0,
            measured_by="sam",
        )
    result = trends.component_trend(store, "bearing", bearing_id)
    assert result["state"] == "threshold_reached"
    assert result["latest_value"] == 26.0
    assert result["crossing_on"] == "2026-01-01"


def test_joint_trend_uses_reference_gap(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    joint = joints.register_joint(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="J1",
        location="abutment",
        joint_type="strip_seal",
        movement_capacity_mm=80.0,
        installed_on="2015-01-01",
        condition=7,
    )
    joint_id = int(joint["id"])
    for on, gap in (("2024-01-01", 40.0), ("2025-01-01", 30.0), ("2026-01-01", 20.0)):
        joints.record_reading(
            store,
            actor=ACTOR,
            joint_id=joint_id,
            measured_on=on,
            gap_mm=gap,
            temperature_c=20.0,
            measured_by="sam",
        )
    result = trends.component_trend(store, "joint", joint_id)
    assert result["state"] == "approaching"
    assert result["threshold"] == joints.MARGIN_ALERT_MM
    assert result["slope_per_year"] == pytest.approx(-10.0, abs=0.05)


def test_fit_r_squared_exact_and_flat() -> None:
    assert trends.fit_r_squared([(0.0, 1.0), (1.0, 3.0), (2.0, 5.0)], 2.0, 1.0) == 1.0
    assert trends.fit_r_squared([(0.0, 4.0), (1.0, 4.0)], 0.0, 4.0) == 1.0
    # y = 0, 2, 2 against x = 0, 1, 2 fits slope 1, intercept 1/3;
    # residuals leave one quarter of the variance unexplained.
    points = [(0.0, 0.0), (1.0, 2.0), (2.0, 2.0)]
    slope, intercept, _ = trends.least_squares(points)
    assert trends.fit_r_squared(points, slope, intercept) == pytest.approx(0.75)


def test_trend_reports_fit_quality_and_crossing_window(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    coating_id = _coating(store, bridge_id)
    _breakdown(store, coating_id, "2024-01-01", 1.0)
    _breakdown(store, coating_id, "2025-01-01", 2.0)
    _breakdown(store, coating_id, "2026-01-01", 3.0)
    result = trends.component_trend(store, "coating", coating_id)
    assert result["r_squared"] > 0.99
    assert result["crossing_earliest_on"] <= result["crossing_on"]
    assert result["crossing_latest_on"] >= result["crossing_on"]


def test_unknown_register_refused(store: Store) -> None:
    with pytest.raises(ValidationError, match="register must be one of"):
        trends.component_trend(store, "sign", 1)


def test_fleet_crossings_rank_soonest_first(store: Store) -> None:
    bridge = make_bridge(store)
    unit = access.register_unit(
        store,
        actor=ACTOR,
        bridge_id=int(bridge["id"]),
        code="AU-1",
        location="north fascia rail",
        unit_type="underbridge_unit",
        rated_load_kg=500.0,
        reach_m=20.0,
        design_life_years=25,
        renewal_cost_cents=45_000_000,
        installed_on="2020-01-01",
        condition=7,
    )
    for measured_on, corrosion in (
        ("2024-01-20", 4.0),
        ("2025-01-20", 6.0),
        ("2026-01-20", 8.0),
    ):
        access.record_proof(
            store,
            actor=ACTOR,
            unit_id=int(unit["id"]),
            measured_on=measured_on,
            load_test_kg=550.0,
            deflection_mm=120.0,
            corrosion_pct=corrosion,
            measured_by="sam",
        )
    result = trends.fleet_crossings(store, as_of="2026-01-20", horizon_years=10)
    assert result["components_checked"] == 1
    assert result["insufficient_data"] == 0
    assert result["crossings_due"] == 1
    assert result["already_crossed"] == 0
    assert result["by_register"] == {"access": 1}
    item = result["items"][0]
    assert item["code"] == "AU-1"
    assert item["threshold"] == pytest.approx(10.0)
    assert "2027-01-01" < item["crossing_on"] < "2028-01-01"
    with pytest.raises(ValidationError, match="horizon_years"):
        trends.fleet_crossings(store, as_of="2026-01-20", horizon_years=0)


def test_tide_battery_trend_projects_low_crossing(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    gauge = tide_gauges.register_gauge(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="TG-TREND",
        location="south pier",
        gauge_type="pressure",
        datum_offset_m=0.35,
        alert_level_m=4.5,
        design_life_years=12,
        renewal_cost_cents=900_000,
        installed_on="2023-01-01",
        condition=8,
    )
    for measured_on, voltage in (
        ("2024-01-01", 12.6),
        ("2025-01-01", 12.3),
        ("2026-01-01", 12.0),
    ):
        tide_gauges.record_level(
            store,
            actor=ACTOR,
            gauge_id=int(gauge["id"]),
            measured_on=measured_on,
            water_level_m=3.0,
            rate_of_rise_m_h=0.1,
            battery_voltage_v=voltage,
            signal_pct=90.0,
            measured_by="sam",
        )
    result = trends.component_trend(store, "tide", int(gauge["id"]))
    assert result["threshold"] == pytest.approx(11.8)
    assert result["latest_value"] == pytest.approx(12.0)
    assert result["state"] == "approaching"


def test_fleet_crossings_queries_do_not_grow_with_fleet(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    for index in range(5):
        unit = access.register_unit(
            store,
            actor=ACTOR,
            bridge_id=bridge_id,
            code=f"AU-{index}",
            location="north fascia rail",
            unit_type="underbridge_unit",
            rated_load_kg=500.0,
            reach_m=20.0,
            design_life_years=25,
            renewal_cost_cents=45_000_000,
            installed_on="2020-01-01",
            condition=7,
        )
        for measured_on, corrosion in (
            ("2024-01-20", 4.0),
            ("2025-01-20", 6.0),
            ("2026-01-20", 8.0),
        ):
            access.record_proof(
                store,
                actor=ACTOR,
                unit_id=int(unit["id"]),
                measured_on=measured_on,
                load_test_kg=550.0,
                deflection_mm=120.0,
                corrosion_pct=corrosion,
                measured_by="sam",
            )
    statements: list[str] = []
    store.conn.set_trace_callback(statements.append)
    try:
        result = trends.fleet_crossings(store, as_of="2026-01-20", horizon_years=10)
    finally:
        store.conn.set_trace_callback(None)
    selects = [text for text in statements if text.lstrip().upper().startswith("SELECT")]
    assert result["components_checked"] == 5
    assert result["crossings_due"] == 5
    # Two queries per register at most, however many components it
    # holds: five access units cost the same as one.
    assert len(selects) <= 2 * len(trends.REGISTERS)


def test_level_shift_step_detected() -> None:
    # Shift of 3 on a baseline spread of 2, sixteen readings:
    # standard error 0.5, so the step is six of them.
    result = trends.level_shift(
        baseline_mean=10.0,
        baseline_std=2.0,
        recent_mean=13.0,
        recent_readings=16,
    )
    assert result["shift_in_baseline_std"] == 1.5
    assert result["z_score"] == 6.0
    assert result["state"] == "level_shifted_up"
    consistent = trends.level_shift(
        baseline_mean=10.0,
        baseline_std=2.0,
        recent_mean=10.4,
        recent_readings=16,
    )
    assert consistent["state"] == "level_consistent_with_baseline"


def test_forecast_interval_band_reaches_threshold() -> None:
    # Projection 10 + 1*5 = 15; half width 1.96 * 2 * sqrt(2)
    # = 5.5437, so the band reaches past a threshold of 20
    # even though the line itself stops at 15.
    result = trends.forecast_interval(
        fitted_latest=10.0,
        slope_per_year=1.0,
        rmse=2.0,
        horizon_years=5.0,
        series_span_years=5.0,
        threshold=20.0,
    )
    assert result["projected_value"] == 15.0
    assert result["half_width"] == 5.5437
    assert result["interval_high"] == 20.5437
    assert result["state"] == "band_reaches_threshold"


def test_trend_coverage_minority_fitted() -> None:
    result = trends.trend_coverage(
        components_total=1000,
        components_with_trend=400,
        median_readings_per_component=6.0,
        median_series_years=4.0,
        registers_covered_share=0.9,
    )
    assert result["fitted_share"] == 0.4
    assert result["state"] == "minority_of_fleet_fitted"


def test_trend_agreement_splitting_cohorts() -> None:
    result = trends.trend_agreement(
        components_fitted=100,
        components_worsening=40,
        components_improving=35,
        median_slope_per_year=-0.1,
        slope_spread_per_year=2.0,
    )
    assert result["worsening_share"] == 0.4
    assert result["state"] == "fleet_splitting_into_cohorts"


def test_trend_break_reversed() -> None:
    result = trends.trend_break_detection(
        observations=24,
        slope_before_per_year=-0.5,
        slope_after_per_year=0.3,
        years_since_break=2.0,
        intervention_at_break_share=0.0,
    )
    assert result["slope_change_per_year"] == 0.8
    assert result["state"] == "trend_reversed_without_intervention_find_cause"


def test_cusum_drift_sustained_shift() -> None:
    # Mean shift 2 with std 2 over 16 observations: the
    # standard error is 0.5, so the evidence is 4 sigmas.
    result = trends.cusum_drift(
        baseline_mean=10.0,
        observed_mean=12.0,
        std_dev=2.0,
        observations=16,
        decision_interval=4.0,
    )
    assert result["standard_error"] == 0.5
    assert result["cusum_statistic"] == 4.0
    assert result["state"] == "sustained_drift_beyond_decision_interval"


def test_seasonal_swing_dwarfs_trend() -> None:
    result = trends.seasonal_adjustment_check(
        seasonal_amplitude=3.0,
        trend_slope_per_year=0.5,
        observations_per_year=4,
        years_observed=5.0,
        residual_std=1.0,
    )
    assert result["signal_ratio"] == 3.0
    assert result["annual_swing"] == 6.0
    assert result["state"] == "seasonal_swing_dwarfs_trend"


def test_outlier_influence_cook_distance() -> None:
    # Residual 2 sigmas at leverage 0.5: distance is
    # (4/2) * (0.5/0.25) = 4, well past influential.
    result = trends.outlier_influence(
        observations=20,
        leverage_share=0.5,
        residual_std_multiple=2.0,
        slope_with_per_year=0.8,
        slope_without_per_year=0.3,
    )
    assert result["cook_distance"] == 4.0
    assert result["slope_change_per_year"] == 0.5
    assert result["state"] == "influential_reading_investigate_before_fitting"


def test_measurement_reliability_averaging_buys_it_back() -> None:
    # True variance 9, error 4 averaged over 4 readings
    # leaves error 1: reliability 9/10.
    result = trends.measurement_reliability(
        true_variance=9.0,
        error_variance=4.0,
        readings_per_visit=4,
        visits=12,
    )
    assert result["reliability_share"] == 0.9
    assert result["attenuation_factor"] == 0.9487
    assert result["state"] == "measurement_reliability_adequate"


def test_autocorrelation_effective_sample() -> None:
    # Correlation 0.5: 100 readings argue like 33.33,
    # standard errors inflate by sqrt(3).
    result = trends.autocorrelation_effective_sample(
        observations=100,
        lag1_correlation=0.5,
        slope_std_error=0.1,
    )
    assert result["effective_observations"] == 33.33
    assert result["std_error_inflation"] == 1.7321
    assert result["state"] == "standard_errors_understated_by_half_again"


def test_changepoint_evidence_strong_shift() -> None:
    # Shift 4 with pooled std 2 and 25 a side: standard
    # error 0.5657, t about 7.07.
    result = trends.changepoint_evidence(
        mean_before=10.0,
        mean_after=14.0,
        pooled_std=2.0,
        observations_before=25,
        observations_after=25,
    )
    assert result["effect_size_std"] == 2.0
    assert result["t_statistic"] == 7.0711
    assert result["state"] == "level_shift_evidence_strong"


def test_rank_correlation_strength() -> None:
    # 80 concordant against 20 discordant: tau 0.6.
    result = trends.rank_correlation_strength(
        concordant_pairs=80,
        discordant_pairs=20,
    )
    assert result["kendall_tau"] == 0.6
    assert result["state"] == "rank_association_moderate"


def test_variance_change_check() -> None:
    # Variance 4 to 9 with 50 samples each: ratio
    # 2.25, clearly beyond sampling noise.
    result = trends.variance_change_check(
        variance_before=4.0,
        variance_after=9.0,
        samples_each=50,
    )
    assert result["variance_ratio"] == 2.25
    assert result["std_deviation_ratio"] == 1.5
    assert result["state"] == "variance_change_clearly_real"


def test_event_rate_change() -> None:
    # Twenty events per hundred exposure doubling to
    # forty: rate ratio two, likely real.
    result = trends.event_rate_change(
        events_before=20,
        exposure_before=100.0,
        events_after=40,
        exposure_after=100.0,
    )
    assert result["rate_ratio"] == 2.0
    assert result["state"] == "rate_change_likely_real"


def test_runs_randomness_check() -> None:
    # Eight runs in twenty-twenty split against 21
    # expected: clustering beyond chance.
    result = trends.runs_randomness_check(
        runs=8,
        first_group=20,
        second_group=20,
    )
    assert result["expected_runs"] == 21.0
    assert result["state"] == "clustering_clearly_beyond_chance"


def test_mann_whitney_check() -> None:
    # U of 80 in ten-ten groups against 50 expected:
    # z 2.27, likely real.
    result = trends.mann_whitney_check(
        u_statistic=80.0,
        first_group=10,
        second_group=10,
    )
    assert result["expected_u"] == 50.0
    assert result["probability_superiority"] == 0.8
    assert result["state"] == "group_difference_likely_real"


def test_spearman_significance() -> None:
    # Rho 0.6 on 27 samples: t 3.75.
    result = trends.spearman_significance(rho=0.6, samples=27)
    assert result["t_statistic"] == 3.75
    assert result["state"] == "correlation_clearly_beyond_chance"


def test_seasonal_amplitude() -> None:
    result = trends.seasonal_amplitude(
        peak_month_share=0.14,
        trough_month_share=0.04,
    )
    assert result["peak_to_trough_ratio"] == 3.5
    assert result["state"] == "peak_triple_trough"


def test_error_decomposition() -> None:
    # MSE 25 with bias two: bias share sixteen percent.
    result = trends.error_decomposition(
        mean_squared_error=25.0,
        bias=2.0,
    )
    assert result["bias_share"] == 0.16
    assert result["rmse"] == 5.0
    assert result["state"] == "error_mixed_bias_and_variance"


def test_trend_significance() -> None:
    result = trends.trend_significance(
        slope_per_year=0.5,
        slope_standard_error=0.1,
        years_observed=10.0,
    )
    assert result["t_ratio"] == 5.0
    assert result["total_change"] == 5.0
    assert result["state"] == "slope_significant"


def test_level_shift_magnitude() -> None:
    result = trends.level_shift_magnitude(
        before_mean=10.0,
        after_mean=13.0,
        pooled_std=2.0,
    )
    assert result["effect_size"] == 1.5
    assert result["state"] == "large_level_shift"


def test_trend_break_test() -> None:
    result = trends.trend_break_test(
        slope_before=0.2,
        slope_after=0.8,
        difference_standard_error=0.15,
    )
    assert result["slope_difference"] == 0.6
    assert result["break_ratio"] == 4.0
    assert result["state"] == "trend_break_clear"


def test_ewma_weight_check() -> None:
    # Smoothing 0.2 remembers about nine samples.
    result = trends.ewma_weight_check(
        smoothing_share=0.2,
        shift_size_std=0.5,
    )
    assert result["effective_memory_samples"] == 9.0
    assert result["state"] == "ewma_weight_workable"


def test_outlier_share_check() -> None:
    result = trends.outlier_share_check(
        observations=200,
        outliers=14,
        expected_share=0.02,
    )
    assert result["observed_share"] == 0.07
    assert result["state"] == "outliers_triple_expected"


def test_gap_impact() -> None:
    result = trends.gap_impact(
        series_days=365,
        missing_days=100,
        longest_gap_days=30,
    )
    assert result["present_days"] == 265
    assert result["state"] == "quarter_of_series_missing"


def test_regime_duration() -> None:
    result = trends.regime_duration(
        observations_in_regime=80,
        total_observations=100,
        switches=4,
    )
    assert result["mean_duration"] == 20.0
    assert result["state"] == "regimes_persistent"


def test_volatility_clustering() -> None:
    # Twenty high periods in a hundred, twelve
    # adjacent pairs against about four expected.
    result = trends.volatility_clustering(
        high_volatility_periods=20,
        total_periods=100,
        adjacent_high_pairs=12,
    )
    assert result["expected_adjacent_pairs"] == 3.96
    assert result["state"] == "volatility_clusters_strongly"


def test_persistence_forecast() -> None:
    # Gap of twenty at 0.5 persistence for two
    # steps leaves five.
    result = trends.persistence_forecast(
        current_value=70.0,
        long_run_mean=50.0,
        persistence_share=0.5,
        steps=2,
    )
    assert result["forecast_value"] == 55.0
    assert result["state"] == "mean_reversion_expected"


def test_half_life_check() -> None:
    result = trends.half_life_check(
        persistence_share=0.5,
        decision_horizon_steps=10,
    )
    assert result["half_life_steps"] == 1.0
    assert result["state"] == "shock_decays_within_horizon"


def test_moving_average_lag() -> None:
    result = trends.moving_average_lag(
        window_periods=13,
        trend_per_period=2.0,
    )
    assert result["lag_periods"] == 6.0
    assert result["lag_bias"] == 12.0
    assert result["state"] == "window_lags_a_year_of_months"


def test_exponential_smoothing_weight() -> None:
    result = trends.exponential_smoothing_weight(
        smoothing_share=0.5,
        periods_back=2,
    )
    assert result["remaining_weight"] == 0.125
    assert result["state"] == "smoothing_balanced"


def test_seasonal_strength() -> None:
    result = trends.seasonal_strength(
        seasonal_variance=80.0,
        residual_variance=20.0,
    )
    assert result["seasonal_strength"] == 0.8
    assert result["state"] == "seasonality_dominates"


def test_trend_strength() -> None:
    result = trends.trend_strength(
        trend_variance=10.0,
        residual_variance=90.0,
    )
    assert result["trend_strength"] == 0.1
    assert result["state"] == "trend_buried_in_noise"


def test_forecastability_entropy() -> None:
    result = trends.forecastability_entropy(
        spectral_entropy_share=0.95,
    )
    assert result["forecastability"] == 0.05
    assert result["state"] == "series_near_white_noise"


def test_intermittency_check() -> None:
    result = trends.intermittency_check(
        zero_periods=60,
        total_periods=100,
        average_demand=2.5,
    )
    assert result["zero_share"] == 0.6
    assert result["state"] == "demand_intermittent"


def test_cable_trend_uses_own_design_threshold(store: Store) -> None:
    from spanmark import cables

    bridge_id = int(make_bridge(store)["id"])
    cable = cables.register_cable(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="S1",
        plane="double_edge",
        anchor_location="deck chainage 42",
        strand_count=37,
        design_tension_kn=2000.0,
        installed_on="2010-05-01",
        condition=8,
    )
    cable_id = int(cable["id"])
    for on, tension in (("2024-01-01", 2000.0), ("2025-01-01", 2050.0), ("2026-01-01", 2100.0)):
        cables.record_tension(
            store,
            actor=ACTOR,
            cable_id=cable_id,
            measured_on=on,
            tension_kn=tension,
            broken_wires=0,
            measured_by="sam",
        )
    result = trends.component_trend(store, "cable", cable_id)
    assert result["threshold"] == 2200.0
    assert result["state"] == "approaching"
    assert result["latest_value"] == 2100.0


def test_flat_series_is_stable_or_improving(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    coating_id = _coating(store, bridge_id)
    for on in ("2024-01-01", "2025-01-01", "2026-01-01"):
        _breakdown(store, coating_id, on, 2.0)
    result = trends.component_trend(store, "coating", coating_id)
    assert result["slope_per_year"] == 0.0
    assert result["crossing_on"] is None
    assert result["state"] == "stable_or_improving"


def test_fleet_crossings_joint_insufficient_and_distant(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    joint = joints.register_joint(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="J1",
        location="abutment",
        joint_type="strip_seal",
        movement_capacity_mm=80.0,
        installed_on="2015-01-01",
        condition=7,
    )
    for on, gap in (("2024-01-01", 40.0), ("2025-01-01", 30.0), ("2026-01-01", 20.0)):
        joints.record_reading(
            store,
            actor=ACTOR,
            joint_id=int(joint["id"]),
            measured_on=on,
            gap_mm=gap,
            temperature_c=20.0,
            measured_by="sam",
        )
    sparse = joints.register_joint(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="J2",
        location="pier",
        joint_type="strip_seal",
        movement_capacity_mm=80.0,
        installed_on="2015-01-01",
        condition=7,
    )
    joints.record_reading(
        store,
        actor=ACTOR,
        joint_id=int(sparse["id"]),
        measured_on="2026-01-01",
        gap_mm=35.0,
        temperature_c=20.0,
        measured_by="sam",
    )
    coating_id = _coating(store, bridge_id)
    for on, pct in (("2024-01-01", 1.0), ("2025-01-01", 1.1), ("2026-01-01", 1.2)):
        _breakdown(store, coating_id, on, pct)
    result = trends.fleet_crossings(store, as_of="2026-01-20", horizon_years=10)
    assert result["components_checked"] == 3
    assert result["insufficient_data"] == 1
    assert result["crossings_due"] == 1
    assert result["by_register"] == {"joint": 1}
    assert result["items"][0]["code"] == "J1"
