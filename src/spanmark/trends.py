"""Reading trends: where a component measurement is heading.

A single reading says where a component is; the series says where
it is going. Each register's readings are fitted with an ordinary
least-squares line over time, and the fit is projected to the
register's alert threshold so planning sees a crossing date, not
just a current value. The fit is reported with its residual
spread, and a series too short or too noisy to trust says so
instead of projecting false precision.
"""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any

from spanmark import joints
from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    DAYS_PER_YEAR,
    median,
    parse_date,
    require_above,
    require_below,
    require_choice,
    require_count,
    require_finite_range,
    require_int_range,
    require_nonnegative,
    require_population,
    require_positive,
    require_sample_count,
    require_share,
    verdict_result,
)

# Reading series per register: parent table, readings table, the
# foreign key, the measured column, and the alert threshold the
# projection aims at. Joint gaps are corrected to the reference
# temperature by the caller series below, not fitted raw.
_SERIES: dict[str, tuple[str, str, str, str, float]] = {
    "bearing": ("bearings", "bearing_readings", "bearing_id", "offset_mm", 25.0),
    "coating": ("coatings", "coating_readings", "coating_id", "breakdown_pct", 5.0),
    "drainage": ("drainage_assets", "drainage_readings", "drainage_id", "blockage_pct", 40.0),
    "cable": ("stay_cables", "cable_readings", "cable_id", "tension_kn", 0.0),
    "lighting": ("lighting_units", "lighting_readings", "unit_id", "average_lux", 0.0),
    "dehumidification": (
        "dehumidification_systems",
        "dehumidification_readings",
        "system_id",
        "relative_humidity_pct",
        0.0,
    ),
    # Access corrosion creeps toward the share that grounds the
    # unit, so its series aims at that fixed threshold.
    "access": ("access_units", "access_readings", "unit_id", "corrosion_pct", 10.0),
    # Machinery vibration climbs toward the alert velocity as
    # bearings and gear teeth wear, so its series aims there.
    "machinery": ("machinery_units", "machinery_readings", "unit_id", "vibration_mm_s", 7.1),
    # Navmark battery voltage sags toward the low threshold as
    # the bank ages, so its series aims there.
    "navmarks": ("navmark_units", "navmark_readings", "unit_id", "battery_voltage_v", 11.8),
    # Tide gauge battery voltage sags toward the same low
    # threshold; water level itself is weather, not wear.
    "tide": ("tide_gauges", "tide_readings", "gauge_id", "battery_voltage_v", 11.8),
    # Pump vibration climbs toward the bearing-damage velocity
    # as impellers wear and mounts loosen.
    "pumps": ("drainage_pumps", "pump_readings", "pump_id", "vibration_mm_s", 7.1),
    # Generator cranking voltage sags toward the no-start
    # threshold as the battery bank ages between test runs.
    "generators": (
        "standby_generators",
        "generator_readings",
        "generator_id",
        "battery_voltage_v",
        23.0,
    ),
    # WIM calibration error drifts toward the limit that makes
    # overload counts evidence of the sensor, not the traffic.
    "wim": ("wim_stations", "wim_readings", "station_id", "calibration_error_pct", 10.0),
    # Signal battery voltage sags toward the level that will
    # not hold the aspects through a grid outage.
    "signals": ("traffic_signals", "signal_readings", "signal_id", "battery_voltage_v", 22.0),
    # Barrier cycle time lengthens toward the advisory limit
    # as drives wear and booms sag out of balance.
    "barrier_machines": (
        "barrier_machines",
        "barrier_machine_readings",
        "machine_id",
        "cycle_seconds",
        12.0,
    ),
}
REGISTERS = (*tuple(_SERIES), "joint")
# A fit needs at least three readings spread over a month before a
# slope means anything; below that the trend is reported as such.
MIN_READINGS = 3
MIN_SPAN_DAYS = 30


def _residual_ss(points: list[tuple[float, float]], slope: float, intercept: float) -> float:
    """Squared distance from the fitted line, summed over the series."""
    return sum((y - (intercept + slope * x)) ** 2 for x, y in points)


def least_squares(points: list[tuple[float, float]]) -> tuple[float, float, float]:
    """Fit y = intercept + slope * x; return slope, intercept, rmse.

    The caller guarantees at least two distinct x values. RMSE is
    in y units, so a reader can judge the fit against the
    threshold distance without a statistics table.
    """
    count = len(points)
    mean_x = sum(x for x, _ in points) / count
    mean_y = sum(y for _, y in points) / count
    sxx = sum((x - mean_x) ** 2 for x, _ in points)
    require_above(sxx, "reading date spread", 0, "zero")
    slope = sum((x - mean_x) * (y - mean_y) for x, y in points) / sxx
    intercept = mean_y - slope * mean_x
    rmse = math.sqrt(_residual_ss(points, slope, intercept) / count)
    return slope, intercept, rmse


def fit_r_squared(points: list[tuple[float, float]], slope: float, intercept: float) -> float:
    """Share of variance the fitted line explains, 0 to 1.

    A flat series has no variance to explain; a line through it
    is a perfect description, so it reports 1 rather than
    dividing by zero. A noisy series reports low, warning the
    reader that the crossing date rests on a weak fit.
    """
    mean_y = sum(y for _, y in points) / len(points)
    total = sum((y - mean_y) ** 2 for _, y in points)
    if total == 0:
        return 1.0
    return max(0.0, 1.0 - _residual_ss(points, slope, intercept) / total)


def robust_trend(readings: list[tuple[str, float]]) -> dict[str, Any]:
    """Theil-Sen slope of a dated series, beside the OLS slope.

    One wild reading — a mis-keyed digit, a sensor swapped
    mid-series — drags a least-squares line toward itself.
    The median of every pairwise slope ignores it: half the
    pairs must move before the estimate does. Reporting both
    slopes turns their disagreement into a data-quality
    signal instead of a silent choice between them.
    """
    if len(readings) < MIN_READINGS:
        raise ValidationError(f"robust trend needs at least {MIN_READINGS} readings")
    dated = sorted((parse_date(day, "measured_on"), float(value)) for day, value in readings)
    origin = dated[0][0]
    points = [(float((day - origin).days), value) for day, value in dated]
    if points[-1][0] < MIN_SPAN_DAYS:
        raise ValidationError(f"robust trend needs a span of at least {MIN_SPAN_DAYS} days")
    pairs = [
        (before, after)
        for index, before in enumerate(points)
        for after in points[index + 1 :]
        if after[0] != before[0]
    ]
    pairwise_slopes = [(after[1] - before[1]) / (after[0] - before[0]) for before, after in pairs]
    rising = sum(1 for before, after in pairs if after[1] > before[1])
    falling = sum(1 for before, after in pairs if after[1] < before[1])
    require_above(len(pairwise_slopes), "pairwise slopes", 0, "zero")
    sen_slope = median(pairwise_slopes)
    sen_intercept = median([value - sen_slope * day for day, value in points])
    ols_slope, _, _ = least_squares(points)
    directed = rising + falling
    outlier = abs(sen_slope - ols_slope) > abs(sen_slope) * 0.5 and sen_slope != 0.0
    return verdict_result(
        (outlier, "outlier_distorts_least_squares"),
        ok_state="slopes_agree",
        readings=len(points),
        span_days=int(points[-1][0]),
        theil_sen_slope_per_year=round(sen_slope * DAYS_PER_YEAR, 4),
        least_squares_slope_per_year=round(ols_slope * DAYS_PER_YEAR, 4),
        fitted_latest=round(sen_intercept + sen_slope * points[-1][0], 4),
        rising_pair_share=round(rising / directed, 4) if directed else None,
        outlier_suspected=outlier,
    )


def level_shift(
    *,
    baseline_mean: float,
    baseline_std: float,
    recent_mean: float,
    recent_readings: int,
) -> dict[str, Any]:
    """Whether recent readings have stepped away from the baseline.

    A slope fit smears a sudden step — a sensor swap, a
    bearing seating, a crack opening — across the whole
    series. Comparing the recent mean with the baseline in
    standard-error units names the step directly, and the
    reading count keeps two odd values from posing as one.
    """
    baseline = require_finite_range(baseline_mean, "baseline_mean", -1_000_000.0, 1_000_000.0)
    spread = require_positive(baseline_std, "baseline_std", max_value=1_000_000.0)
    recent = require_finite_range(recent_mean, "recent_mean", -1_000_000.0, 1_000_000.0)
    count = require_count(recent_readings, "recent_readings", max_count=100_000)
    shift = recent - baseline
    standard_error = spread / math.sqrt(count)
    z_score = shift / standard_error if standard_error else 0.0
    return verdict_result(
        (count < 3, "too_few_recent_readings"),
        (z_score >= 3.0, "level_shifted_up"),
        (z_score <= -3.0, "level_shifted_down"),
        (abs(z_score) >= 2.0, "level_shift_suspected"),
        ok_state="level_consistent_with_baseline",
        shift=round(shift, 4),
        shift_in_baseline_std=round(shift / spread, 3),
        z_score=round(z_score, 3),
        recent_readings=count,
    )


def forecast_interval(
    *,
    fitted_latest: float,
    slope_per_year: float,
    rmse: float,
    horizon_years: float,
    series_span_years: float,
    threshold: float,
) -> dict[str, Any]:
    """Projected value with its widening uncertainty band.

    A trend line projected a decade past a two-year series
    is a guess wearing a ruler. The prediction band widens
    with the square root of how far beyond the observed
    span the projection reaches, so the same slope earns a
    narrow band inside the data and an honest one outside
    it. Whether the band, not just the line, crosses the
    threshold is the planning question: a line below the
    threshold whose band is above it is not reassurance.
    """
    fitted = require_finite_range(fitted_latest, "fitted_latest", -1_000_000.0, 1_000_000.0)
    slope = require_finite_range(slope_per_year, "slope_per_year", -1_000_000.0, 1_000_000.0)
    residual = require_finite_range(rmse, "rmse", 0.0, 1_000_000.0)
    horizon = require_positive(horizon_years, "horizon_years", max_value=200.0)
    span = require_positive(series_span_years, "series_span_years", max_value=200.0)
    limit = require_finite_range(threshold, "threshold", -1_000_000.0, 1_000_000.0)
    projected = fitted + slope * horizon
    half_width = 1.96 * residual * math.sqrt(1.0 + horizon / span)
    upper = projected + half_width
    lower = projected - half_width
    rising = slope > 0.0
    return verdict_result(
        (rising and lower >= limit, "band_entirely_past_threshold"),
        (rising and upper >= limit, "band_reaches_threshold"),
        (not rising and upper <= limit, "band_entirely_past_threshold"),
        (not rising and lower <= limit, "band_reaches_threshold"),
        ok_state="band_clear_of_threshold",
        projected_value=round(projected, 4),
        interval_low=round(lower, 4),
        interval_high=round(upper, 4),
        half_width=round(half_width, 4),
        extrapolation_ratio=round(horizon / span, 3),
    )


def _series_points(
    store: Store, register: str, component_id: int
) -> tuple[list[tuple[date, float]], float]:
    if register == "joint":
        return _joint_points(store, component_id)
    parent, readings, foreign_key, column, threshold = _SERIES[register]
    store.require_row(parent, component_id)
    rows = store.fetch_all(
        f"SELECT measured_on, {column} AS value FROM {readings} "
        f"WHERE {foreign_key} = ? ORDER BY measured_on, id",
        (component_id,),
    )
    # Bearing offset alerts on magnitude, so its series is fitted
    # as absolute travel from the plinth centre, not signed drift.
    points = [
        (
            parse_date(str(row["measured_on"]), "measured_on"),
            abs(float(row["value"])) if register == "bearing" else float(row["value"]),
        )
        for row in rows
    ]
    # Some thresholds live on the component row itself: cable
    # tension aims above design, lamps dim toward their required
    # lux, humidity creeps toward the space's target.
    own_threshold = {
        "cable": ("stay_cables", "design_tension_kn", 1.10),
        "lighting": ("lighting_units", "required_lux", 1.0),
        "dehumidification": ("dehumidification_systems", "target_rh_pct", 1.0),
    }.get(register)
    if own_threshold is not None:
        table, field, factor = own_threshold
        threshold = float(store.require_row(table, component_id)[field]) * factor
    return points, threshold


def _joint_points(store: Store, joint_id: int) -> tuple[list[tuple[date, float]], float]:
    """Reference-gap series for a joint, temperature-corrected.

    Raw gap readings swing with deck temperature, so fitting them
    directly would fit the seasons. Each reading is corrected to
    the 20 C reference gap first; the threshold is the closure
    margin, fitted as a falling series toward it.
    """
    joint = store.require_row("expansion_joints", joint_id)
    bridge = store.require_row("bridges", int(joint["bridge_id"]))
    rows = store.fetch_all(
        "SELECT measured_on, gap_mm, temperature_c FROM joint_readings "
        "WHERE joint_id = ? ORDER BY measured_on, id",
        (joint_id,),
    )
    points = [
        (
            parse_date(str(row["measured_on"]), "measured_on"),
            joints.reference_gap_mm(
                float(row["gap_mm"]), float(row["temperature_c"]), float(bridge["length_m"])
            ),
        )
        for row in rows
    ]
    return points, joints.MARGIN_ALERT_MM


def component_trend(store: Store, register: str, component_id: int) -> dict[str, Any]:
    """Trend and threshold-crossing projection for one component.

    Direction is judged against the threshold: a series moving
    toward it projects a crossing date, a series moving away or
    flat projects none, and a series already past the threshold
    reports the crossing as reached. Short or single-month series
    are reported as insufficient rather than fitted.
    """
    require_choice(register, "register", REGISTERS)
    points, threshold = _series_points(store, register, component_id)
    return _trend_result(register, component_id, points, threshold)


def _trend_result(
    register: str,
    component_id: int,
    points: list[tuple[date, float]],
    threshold: float,
) -> dict[str, Any]:
    """Fit one series and judge its threshold crossing."""
    result: dict[str, Any] = {
        "register": register,
        "component_id": component_id,
        "readings": len(points),
        "threshold": threshold,
        "latest_value": points[-1][1] if points else None,
        "latest_on": points[-1][0].isoformat() if points else None,
    }
    span_days = (points[-1][0] - points[0][0]).days if len(points) > 1 else 0
    if len(points) < MIN_READINGS or span_days < MIN_SPAN_DAYS:
        result.update(
            verdict_result(
                ok_state="insufficient_data",
                slope_per_year=None,
                rmse=None,
                r_squared=None,
                crossing_on=None,
            )
        )
        return result
    origin = points[0][0]
    xy = [(float((day - origin).days), value) for day, value in points]
    slope, intercept, rmse = least_squares(xy)
    latest_fit = intercept + slope * xy[-1][0]
    result.update(
        {
            "slope_per_year": round(slope * DAYS_PER_YEAR, 4),
            "rmse": round(rmse, 4),
            "r_squared": round(fit_r_squared(xy, slope, intercept), 4),
            "fitted_latest": round(latest_fit, 4),
        }
    )
    already_past = (slope >= 0 and latest_fit >= threshold) or (
        slope < 0 and latest_fit <= threshold
    )
    moving_toward = (slope > 0 and latest_fit < threshold) or (slope < 0 and latest_fit > threshold)
    if already_past:
        result.update(verdict_result(ok_state="threshold_reached", crossing_on=result["latest_on"]))
    elif moving_toward:
        days_to_cross = (threshold - intercept) / slope
        crossing = origin + timedelta(days=math.ceil(days_to_cross))
        # The residual spread shifts the crossing by rmse/|slope|
        # days either way; reporting that window keeps a noisy
        # fit from reading as a precise date.
        window_days = math.ceil(rmse / abs(slope)) if slope else 0
        result.update(
            verdict_result(
                ok_state="approaching",
                crossing_on=crossing.isoformat(),
                crossing_earliest_on=(crossing - timedelta(days=window_days)).isoformat(),
                crossing_latest_on=(crossing + timedelta(days=window_days)).isoformat(),
            )
        )
    else:
        result.update(verdict_result(ok_state="stable_or_improving", crossing_on=None))
    return result


# Registers whose threshold is stated per component: the parent
# column carrying it and the factor applied to that column.
_THRESHOLD_COLUMNS = {
    "cable": ("design_tension_kn", 1.10),
    "lighting": ("required_lux", 1.0),
    "dehumidification": ("target_rh_pct", 1.0),
}


def _fleet_trends(store: Store, register: str) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Trend for every in-service component of one register.

    Two queries per register however large the fleet: the parents,
    then every reading for those parents in one set, grouped in
    memory. The single-component path keeps its own queries; the
    fit itself is shared, so both paths judge identically.
    """
    if register == "joint":
        parents = store.fetch_all(
            "SELECT j.id, j.code, j.bridge_id, b.length_m FROM expansion_joints j "
            "JOIN bridges b ON b.id = j.bridge_id "
            "WHERE j.status = 'in_service' ORDER BY j.id"
        )
        if not parents:
            return []
        marks = ", ".join("?" for _ in parents)
        readings = store.fetch_all(
            "SELECT joint_id AS component_id, measured_on, gap_mm, temperature_c "
            f"FROM joint_readings WHERE joint_id IN ({marks}) "
            "ORDER BY joint_id, measured_on, id",
            tuple(int(row["id"]) for row in parents),
        )
        lengths = {int(row["id"]): float(row["length_m"]) for row in parents}
        grouped: dict[int, list[tuple[date, float]]] = {int(row["id"]): [] for row in parents}
        for row in readings:
            owner = int(row["component_id"])
            grouped[owner].append(
                (
                    parse_date(str(row["measured_on"]), "measured_on"),
                    joints.reference_gap_mm(
                        float(row["gap_mm"]), float(row["temperature_c"]), lengths[owner]
                    ),
                )
            )
        return [
            (
                dict(row),
                _trend_result(
                    "joint", int(row["id"]), grouped[int(row["id"])], joints.MARGIN_ALERT_MM
                ),
            )
            for row in parents
        ]
    parent, readings_table, foreign_key, column, threshold = _SERIES[register]
    stated = _THRESHOLD_COLUMNS.get(register)
    extra = f", {stated[0]}" if stated else ""
    parents = store.fetch_all(
        f"SELECT id, code, bridge_id{extra} FROM {parent} WHERE status = 'in_service' ORDER BY id"
    )
    if not parents:
        return []
    marks = ", ".join("?" for _ in parents)
    readings = store.fetch_all(
        f"SELECT {foreign_key} AS component_id, measured_on, {column} AS value "
        f"FROM {readings_table} WHERE {foreign_key} IN ({marks}) "
        f"ORDER BY {foreign_key}, measured_on, id",
        tuple(int(row["id"]) for row in parents),
    )
    grouped = {int(row["id"]): [] for row in parents}
    for row in readings:
        value = float(row["value"])
        grouped[int(row["component_id"])].append(
            (
                parse_date(str(row["measured_on"]), "measured_on"),
                abs(value) if register == "bearing" else value,
            )
        )
    answer = []
    for row in parents:
        limit = float(row[stated[0]]) * stated[1] if stated else threshold
        answer.append(
            (dict(row), _trend_result(register, int(row["id"]), grouped[int(row["id"])], limit))
        )
    return answer


def fleet_crossings(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Components projected to cross their alert threshold in time.

    One trend answers for one component; planning needs the
    fleet view: every in-service component whose fitted series
    reaches its register threshold inside the horizon, soonest
    first, with the already-crossed separated from the merely
    approaching so overdue work is not hidden inside forecasts.
    Components with too little history are counted, not fitted,
    because a crossing date invented from two readings would
    schedule real money on noise.
    """
    horizon_years = require_int_range(horizon_years, "horizon_years", 1, 50)
    start = parse_date(as_of, "as_of")
    horizon_end = start.replace(year=start.year + horizon_years)
    crossings: list[dict[str, Any]] = []
    checked = 0
    insufficient = 0
    for register in REGISTERS:
        for row, trend in _fleet_trends(store, register):
            checked += 1
            if trend["state"] == "insufficient_data":
                insufficient += 1
                continue
            crossing_on = trend["crossing_on"]
            if crossing_on is None or str(crossing_on) > horizon_end.isoformat():
                continue
            crossings.append(
                {
                    "register": register,
                    "component_id": int(row["id"]),
                    "code": row["code"],
                    "bridge_id": int(row["bridge_id"]),
                    "state": trend["state"],
                    "crossing_on": crossing_on,
                    "threshold": trend["threshold"],
                    "latest_value": trend["latest_value"],
                    "slope_per_year": trend["slope_per_year"],
                }
            )
    crossings.sort(
        key=lambda item: (str(item["crossing_on"]), item["register"], item["component_id"])
    )
    by_register: dict[str, int] = {}
    for item in crossings:
        by_register[item["register"]] = by_register.get(item["register"], 0) + 1
    already = sum(1 for item in crossings if item["state"] == "threshold_reached")
    return verdict_result(
        (bool(already), "thresholds_already_crossed"),
        ok_state="crossings_approaching_only",
        as_of=as_of,
        horizon_years=horizon_years,
        horizon_end=horizon_end.isoformat(),
        components_checked=checked,
        insufficient_data=insufficient,
        crossings_due=len(crossings),
        already_crossed=already,
        by_register=by_register,
        items=crossings,
    )


def trend_coverage(
    *,
    components_total: int,
    components_with_trend: int,
    median_readings_per_component: float,
    median_series_years: float,
    registers_covered_share: float,
) -> dict[str, Any]:
    """How much of the fleet trend forecasting can see.

    A crossing forecast is only as complete as the
    reading history behind it. Components with two
    readings cannot be fitted, registers whose readings
    began last year have no slope worth the name, and
    the fleet view silently becomes a view of the
    well-instrumented subset — usually the newest
    bridges, which needed the forecast least. Coverage
    states the fitted share, the typical series length
    in readings and years, and whether whole registers
    are dark, because a planning horizon built on a
    third of the fleet should be argued about as a
    third, not discovered as one when the unfitted
    components fail on their own schedule.
    """
    total = require_int_range(components_total, "components_total", 1, 10_000_000)
    fitted = require_int_range(components_with_trend, "components_with_trend", 0, 10_000_000)
    readings = require_finite_range(
        median_readings_per_component, "median_readings_per_component", 0.0, 100_000.0
    )
    years = require_finite_range(median_series_years, "median_series_years", 0.0, 200.0)
    registers = require_share(registers_covered_share, "registers_covered_share")
    fitted_share = fitted / total
    return verdict_result(
        (registers < 0.7, "whole_registers_dark_to_trends"),
        (fitted_share < 0.5, "minority_of_fleet_fitted"),
        (years < 2.0, "series_too_short_for_slopes"),
        (fitted_share >= 0.85, "trend_coverage_sound"),
        ok_state="trend_coverage_partial",
        fitted_share=round(fitted_share, 4),
        median_readings=readings,
        median_series_years=years,
        registers_covered_share=registers,
    )


def trend_agreement(
    *,
    components_fitted: int,
    components_worsening: int,
    components_improving: int,
    median_slope_per_year: float,
    slope_spread_per_year: float,
) -> dict[str, Any]:
    """Whether fitted trends tell one fleet story or many.

    A median slope near zero can mean a stable fleet
    or half the fleet collapsing while the other half
    recovers, and the two demand opposite programmes.
    The worsening and improving shares separate them,
    and the spread of slopes says whether the median
    represents anyone: a wide spread around a benign
    median is a fleet splitting into cohorts, usually
    by age or exposure, and the cohort split is the
    finding. Agreement in the worsening direction is
    the one case where a fleet-wide treatment programme
    is honestly justified by trends alone.
    """
    fitted = require_finite_range(float(components_fitted), "components_fitted", 1.0, 1_000_000.0)
    worsening = require_finite_range(
        float(components_worsening), "components_worsening", 0.0, 1_000_000.0
    )
    improving = require_finite_range(
        float(components_improving), "components_improving", 0.0, 1_000_000.0
    )
    median = require_finite_range(median_slope_per_year, "median_slope_per_year", -1_000.0, 1_000.0)
    spread = require_finite_range(slope_spread_per_year, "slope_spread_per_year", 0.0, 1_000.0)
    worsening_share = worsening / fitted
    improving_share = improving / fitted
    return verdict_result(
        (worsening_share >= 0.7, "fleet_worsening_together"),
        (
            worsening_share >= 0.3 and improving_share >= 0.3,
            "fleet_splitting_into_cohorts",
        ),
        (spread >= abs(median) * 4.0 and spread > 0, "median_represents_nobody"),
        (improving_share >= 0.6, "fleet_improving_together"),
        ok_state="fleet_mostly_stable",
        worsening_share=round(worsening_share, 4),
        improving_share=round(improving_share, 4),
        median_slope_per_year=median,
        slope_spread_per_year=spread,
    )


def trend_break_detection(
    *,
    observations: int,
    slope_before_per_year: float,
    slope_after_per_year: float,
    years_since_break: float,
    intervention_at_break_share: float,
) -> dict[str, Any]:
    """Whether a trend broke, and whether anything explains it.

    A slope change after an intervention is the
    intervention working or failing; the same break
    with no intervention is the asset changing
    behaviour, which demands a cause. Years since
    the break state whether the new slope is
    measured or extrapolated from two points.
    """
    count = require_finite_range(float(observations), "observations", 0.0, 10_000_000.0)
    before = require_finite_range(slope_before_per_year, "slope_before_per_year", -1_000.0, 1_000.0)
    after = require_finite_range(slope_after_per_year, "slope_after_per_year", -1_000.0, 1_000.0)
    years = require_finite_range(years_since_break, "years_since_break", 0.0, 1_000.0)
    intervention = require_share(intervention_at_break_share, "intervention_at_break_share")
    change = after - before
    reversed_sign = (before < 0 < after) or (after < 0 < before)
    return verdict_result(
        (count < 6, "too_few_observations_to_call_a_break"),
        (
            reversed_sign and intervention < 0.5,
            "trend_reversed_without_intervention_find_cause",
        ),
        (reversed_sign, "intervention_reversed_the_trend"),
        (abs(change) >= abs(before) and before != 0, "slope_doubled_after_break"),
        ok_state="no_material_trend_break",
        slope_change_per_year=round(change, 4),
        years_since_break=years,
        observations=int(count),
    )


def cusum_drift(
    *,
    baseline_mean: float,
    observed_mean: float,
    std_dev: float,
    observations: int,
    decision_interval: float,
) -> dict[str, Any]:
    """Cumulative drift from a baseline, in standard errors.

    Single readings scatter; a sustained shift accumulates.
    Dividing the mean shift by its standard error states
    how many sigmas of evidence the series carries, so a
    small shift seen many times outranks a large shift
    seen once — which is how bearings actually announce
    themselves.
    """
    baseline = require_finite_range(baseline_mean, "baseline_mean", -1_000_000.0, 1_000_000.0)
    observed = require_finite_range(observed_mean, "observed_mean", -1_000_000.0, 1_000_000.0)
    std = require_positive(std_dev, "std_dev", max_value=1_000_000.0)
    count = require_sample_count(observations, "observations")
    interval = require_positive(decision_interval, "decision_interval", max_value=100.0)
    shift = observed - baseline
    standard_error = std / math.sqrt(count)
    statistic = shift / standard_error
    return verdict_result(
        (count < 5, "too_few_observations_for_cusum"),
        (abs(statistic) >= interval, "sustained_drift_beyond_decision_interval"),
        (abs(statistic) >= interval / 2.0, "drift_accumulating_watch_closely"),
        ok_state="no_sustained_drift_from_baseline",
        mean_shift=round(shift, 4),
        standard_error=round(standard_error, 4),
        cusum_statistic=round(statistic, 4),
        observations=count,
    )


def seasonal_adjustment_check(
    *,
    seasonal_amplitude: float,
    trend_slope_per_year: float,
    observations_per_year: int,
    years_observed: float,
    residual_std: float,
) -> dict[str, Any]:
    """Whether seasonality is hiding or faking the trend.

    Thermal movement breathes with the year; fitted raw,
    a series sampled mostly in summer invents a trend
    out of weather. Amplitude against residual spread
    states whether the seasonal term is real, and whole
    cycles observed state whether it can be separated
    from the slope at all.
    """
    amplitude = require_finite_range(seasonal_amplitude, "seasonal_amplitude", 0.0, 1_000_000.0)
    slope = require_finite_range(trend_slope_per_year, "trend_slope_per_year", -1_000.0, 1_000.0)
    per_year = require_count(observations_per_year, "observations_per_year", max_count=366)
    years = require_finite_range(years_observed, "years_observed", 0.0, 200.0)
    residual = require_positive(residual_std, "residual_std", max_value=1_000_000.0)
    cycles = years
    signal_ratio = amplitude / residual
    annual_swing = 2.0 * amplitude
    return verdict_result(
        (per_year < 4, "too_sparse_to_separate_season_from_trend"),
        (cycles < 2.0, "under_two_cycles_season_and_trend_confounded"),
        (signal_ratio >= 2.0 and abs(slope) < amplitude, "seasonal_swing_dwarfs_trend"),
        (signal_ratio >= 1.0, "seasonal_term_real_adjust_before_fitting"),
        ok_state="seasonality_small_against_residuals",
        signal_ratio=round(signal_ratio, 4),
        annual_swing=round(annual_swing, 4),
        cycles_observed=round(cycles, 2),
        observations_total=round(per_year * years, 2),
    )


def outlier_influence(
    *,
    observations: int,
    leverage_share: float,
    residual_std_multiple: float,
    slope_with_per_year: float,
    slope_without_per_year: float,
) -> dict[str, Any]:
    """Whether one reading is steering the whole trend.

    A point far from the rest in time has leverage; a
    point far from the line has residual; together they
    bend the slope. Cook-style distance combines both,
    and the slope with and without the point states the
    damage in units the planner actually uses.
    """
    count = require_sample_count(observations, "observations")
    leverage = require_share(leverage_share, "leverage_share")
    residual = require_finite_range(residual_std_multiple, "residual_std_multiple", 0.0, 100.0)
    with_point = require_finite_range(slope_with_per_year, "slope_with_per_year", -1_000.0, 1_000.0)
    without = require_finite_range(
        slope_without_per_year, "slope_without_per_year", -1_000.0, 1_000.0
    )
    if leverage >= 1.0:
        distance = float("inf")
    else:
        distance = (residual**2 / 2.0) * (leverage / (1.0 - leverage) ** 2)
    slope_change = with_point - without
    sign_flip = (with_point < 0 < without) or (without < 0 < with_point)
    return verdict_result(
        (count < 6, "too_few_observations_to_judge_influence"),
        (sign_flip, "one_reading_flips_the_trend_sign"),
        (distance >= 1.0, "influential_reading_investigate_before_fitting"),
        (distance >= 4.0 / count, "reading_worth_a_second_look"),
        ok_state="no_single_reading_steers_trend",
        cook_distance=round(distance, 4) if distance != float("inf") else None,
        slope_change_per_year=round(slope_change, 4),
        leverage_share=leverage,
    )


def measurement_reliability(
    *,
    true_variance: float,
    error_variance: float,
    readings_per_visit: int,
    visits: int,
) -> dict[str, Any]:
    """How much of the observed spread is real.

    Noisy readings attenuate every trend fitted through
    them: reliability is true variance over total, and
    averaging readings per visit buys it back. Below
    half, the series is mostly instrument and slopes
    fitted to it understate deterioration by design.
    """
    true_var = require_finite_range(true_variance, "true_variance", 0.0, 1e12)
    error_var = require_finite_range(error_variance, "error_variance", 0.0, 1e12)
    readings = require_count(readings_per_visit, "readings_per_visit", max_count=10_000)
    visit_count = require_count(visits, "visits", max_count=10_000_000)
    averaged_error = error_var / readings
    reliability = true_var / (true_var + averaged_error) if true_var + averaged_error else 0.0
    return verdict_result(
        (visit_count < 4, "too_few_visits_to_estimate_reliability"),
        (reliability < 0.5, "series_mostly_measurement_noise"),
        (reliability < 0.8, "trends_attenuated_by_measurement_error"),
        ok_state="measurement_reliability_adequate",
        reliability_share=round(reliability, 4),
        attenuation_factor=round(math.sqrt(reliability), 4),
        averaged_error_variance=round(averaged_error, 4),
    )


def autocorrelation_effective_sample(
    *,
    observations: int,
    lag1_correlation: float,
    slope_std_error: float,
) -> dict[str, Any]:
    """Effective sample size when readings remember yesterday.

    Serially correlated readings carry less information
    than their count claims: at lag-one correlation of
    a half, a hundred readings argue like thirty-three.
    Standard errors fitted as if independent understate
    uncertainty by the square root of that ratio.
    """
    count = require_sample_count(observations, "observations")
    correlation = require_finite_range(lag1_correlation, "lag1_correlation", -0.99, 0.99)
    std_error = require_finite_range(slope_std_error, "slope_std_error", 0.0, 1_000_000.0)
    effective = count * (1.0 - correlation) / (1.0 + correlation)
    inflation = math.sqrt(count / effective) if effective else 0.0
    return verdict_result(
        (correlation >= 0.7, "readings_strongly_autocorrelated"),
        (effective < 10, "effective_sample_under_ten"),
        (inflation >= 1.5, "standard_errors_understated_by_half_again"),
        ok_state="autocorrelation_mild",
        effective_observations=round(effective, 2),
        std_error_inflation=round(inflation, 4),
        corrected_std_error=round(std_error * inflation, 4),
    )


def changepoint_evidence(
    *,
    mean_before: float,
    mean_after: float,
    pooled_std: float,
    observations_before: int,
    observations_after: int,
) -> dict[str, Any]:
    """Evidence that a level actually shifted at a point.

    Before-and-after means differ by weather as often
    as by intervention. Effect size in pooled standard
    deviations and the t statistic against sample sizes
    state whether the shift is a finding or a story
    told around two noisy averages.
    """
    before = require_finite_range(mean_before, "mean_before", -1_000_000.0, 1_000_000.0)
    after = require_finite_range(mean_after, "mean_after", -1_000_000.0, 1_000_000.0)
    std = require_positive(pooled_std, "pooled_std", max_value=1_000_000.0)
    count_before = require_count(observations_before, "observations_before", max_count=10_000_000)
    count_after = require_count(observations_after, "observations_after", max_count=10_000_000)
    shift = after - before
    standard_error = std * math.sqrt(1.0 / count_before + 1.0 / count_after)
    statistic = shift / standard_error
    return verdict_result(
        (min(count_before, count_after) < 5, "too_few_observations_either_side"),
        (abs(statistic) >= 3.0, "level_shift_evidence_strong"),
        (abs(statistic) >= 2.0, "level_shift_evidence_moderate"),
        ok_state="no_convincing_level_shift",
        shift=round(shift, 4),
        effect_size_std=round(shift / std, 4),
        t_statistic=round(statistic, 4),
        standard_error=round(standard_error, 4),
    )


def rank_correlation_strength(
    *,
    concordant_pairs: int,
    discordant_pairs: int,
) -> dict[str, Any]:
    """Kendall tau from concordant and discordant pairs.

    Rank correlation survives outliers that wreck
    Pearson on condition scores. Tau states the excess
    of agreeing pairs, and the pair count states whether
    the association is measured or anecdotal.
    """
    concordant = require_count(
        concordant_pairs, "concordant_pairs", max_count=10_000_000, min_count=0
    )
    discordant = require_count(
        discordant_pairs, "discordant_pairs", max_count=10_000_000, min_count=0
    )
    total = concordant + discordant
    require_above(total, "total pairs", 0, "zero")
    tau = (concordant - discordant) / total
    return verdict_result(
        (total < 45, "too_few_pairs_to_judge_association"),
        (abs(tau) < 0.1, "rank_association_negligible"),
        (abs(tau) >= 0.7, "rank_association_strong"),
        (abs(tau) >= 0.4, "rank_association_moderate"),
        ok_state="rank_association_weak",
        kendall_tau=round(tau, 4),
        concordant_share=round(concordant / total, 4),
    )


def variance_change_check(
    *,
    variance_before: float,
    variance_after: float,
    samples_each: int,
) -> dict[str, Any]:
    """Whether scatter changed, not just the mean.

    A repair programme can hold average condition while
    variance doubles, hiding a splitting fleet. The
    variance ratio against its sampling spread states
    whether the widening is real or noise.
    """
    before = require_positive(variance_before, "variance_before", max_value=1e12)
    after = require_positive(variance_after, "variance_after", max_value=1e12)
    samples = require_count(samples_each, "samples_each", max_count=10_000_000)
    ratio = after / before
    log_ratio = math.log(ratio)
    std_error = math.sqrt(4.0 / max(samples - 1, 1))
    z = log_ratio / std_error if std_error else 0.0
    return verdict_result(
        (samples < 20, "too_few_samples_to_judge_variance"),
        (abs(z) >= 2.58, "variance_change_clearly_real"),
        (abs(z) >= 1.96, "variance_change_likely_real"),
        ok_state="variance_change_within_noise",
        variance_ratio=round(ratio, 4),
        std_deviation_ratio=round(math.sqrt(ratio), 4),
        z_statistic=round(z, 3),
    )


def event_rate_change(
    *,
    events_before: int,
    exposure_before: float,
    events_after: int,
    exposure_after: float,
) -> dict[str, Any]:
    """Defect rate change with exposure priced in.

    More defects after doubling inspections is not
    deterioration. Rates per exposure and their ratio,
    with Poisson spread, state whether the underlying
    rate moved or only the looking did.
    """
    before_events = require_count(events_before, "events_before", max_count=10_000_000, min_count=0)
    after_events = require_count(events_after, "events_after", max_count=10_000_000, min_count=0)
    before_exposure = require_positive(exposure_before, "exposure_before", max_value=1e12)
    after_exposure = require_positive(exposure_after, "exposure_after", max_value=1e12)
    rate_before = before_events / before_exposure
    rate_after = after_events / after_exposure
    if before_events == 0 or after_events == 0:
        ratio = None
        z = 0.0
    else:
        ratio = rate_after / rate_before
        z = math.log(ratio) / math.sqrt(1.0 / before_events + 1.0 / after_events)
    return verdict_result(
        (before_events < 5 or after_events < 5, "too_few_events_to_judge_rate"),
        (abs(z) >= 2.58, "rate_change_clearly_real"),
        (abs(z) >= 1.96, "rate_change_likely_real"),
        ok_state="rate_change_within_poisson_noise",
        rate_before=round(rate_before, 4),
        rate_after=round(rate_after, 4),
        rate_ratio=round(ratio, 4) if ratio is not None else None,
        z_statistic=round(z, 3),
    )


def runs_randomness_check(
    *,
    runs: int,
    first_group: int,
    second_group: int,
) -> dict[str, Any]:
    """Whether a sequence alternates as chance expects.

    Too few runs means clustering: defects bunching by
    crew, season, or bridge. Expected runs and the
    z score state whether the bunching is structure
    or coincidence.
    """
    observed = require_count(runs, "runs", max_count=10_000_000)
    first = require_count(first_group, "first_group", max_count=10_000_000)
    second = require_count(second_group, "second_group", max_count=10_000_000)
    total = first + second
    expected = 2.0 * first * second / total + 1.0
    variance = (
        2.0 * first * second * (2.0 * first * second - total) / (total**2 * (total - 1.0))
        if total > 1
        else 0.0
    )
    z = (observed - expected) / math.sqrt(variance) if variance > 0 else 0.0
    return verdict_result(
        (total < 20, "sequence_too_short_to_judge_runs"),
        (z <= -2.58, "clustering_clearly_beyond_chance"),
        (z >= 2.58, "alternation_clearly_beyond_chance"),
        (abs(z) >= 1.96, "runs_pattern_likely_real"),
        ok_state="runs_consistent_with_chance",
        expected_runs=round(expected, 2),
        z_statistic=round(z, 3),
    )


def mann_whitney_check(
    *,
    u_statistic: float,
    first_group: int,
    second_group: int,
) -> dict[str, Any]:
    """Rank-sum difference between two groups.

    Condition distributions are skewed, so rank tests
    judge group differences without normality theatre.
    U against its chance mean and spread states
    whether one fleet really runs worse than another.
    """
    u_value = require_nonnegative(u_statistic, "u_statistic", max_value=1e12)
    first = require_count(first_group, "first_group", max_count=10_000_000)
    second = require_count(second_group, "second_group", max_count=10_000_000)
    mean_u = first * second / 2.0
    std_u = math.sqrt(first * second * (first + second + 1) / 12.0)
    z = (u_value - mean_u) / std_u if std_u else 0.0
    return verdict_result(
        (first < 8 or second < 8, "groups_too_small_for_rank_test"),
        (abs(z) >= 2.58, "group_difference_clearly_real"),
        (abs(z) >= 1.96, "group_difference_likely_real"),
        ok_state="group_difference_within_chance",
        expected_u=round(mean_u, 2),
        z_statistic=round(z, 3),
        probability_superiority=round(u_value / (first * second), 4),
    )


def spearman_significance(
    *,
    rho: float,
    samples: int,
) -> dict[str, Any]:
    """Whether a rank correlation clears chance.

    A rho from twelve bridges is a story; from a
    hundred it is evidence. The t statistic states
    which, at the sample size actually collected.
    """
    correlation = require_finite_range(rho, "rho", -0.999, 0.999)
    count = require_count(samples, "samples", max_count=10_000_000, min_count=3)
    t_statistic = correlation * math.sqrt((count - 2) / (1.0 - correlation**2))
    return verdict_result(
        (count < 20, "too_few_samples_to_judge_correlation"),
        (abs(t_statistic) >= 2.58, "correlation_clearly_beyond_chance"),
        (abs(t_statistic) >= 1.96, "correlation_likely_beyond_chance"),
        ok_state="correlation_within_chance",
        t_statistic=round(t_statistic, 3),
        variance_explained_share=round(correlation**2, 4),
    )


def seasonal_amplitude(
    *,
    peak_month_share: float,
    trough_month_share: float,
) -> dict[str, Any]:
    """Seasonal swing in defect discovery or workload.

    Work arriving three times faster in peak month
    than trough breaks flat staffing. Amplitude
    against the even-share baseline states how much
    seasonal flex the programme needs.
    """
    peak = require_share(peak_month_share, "peak_month_share")
    trough = require_share(trough_month_share, "trough_month_share")
    require_below(trough, "trough_month_share", peak, "peak_month_share", allow_equal=True)
    even = 1.0 / 12.0
    return verdict_result(
        (peak >= even * 2.0, "peak_month_double_even_share"),
        (trough > 0 and peak / trough >= 3.0, "peak_triple_trough"),
        (peak <= even * 1.2, "seasonality_weak"),
        ok_state="seasonality_moderate",
        peak_to_trough_ratio=round(peak / trough, 4) if trough else None,
        peak_index=round(peak / even, 4),
        trough_index=round(trough / even, 4),
    )


def error_decomposition(
    *,
    mean_squared_error: float,
    bias: float,
) -> dict[str, Any]:
    """Bias against variance inside forecast error.

    Squared error splits into systematic bias, which
    recalibration fixes, and variance, which only
    better information fixes. Shares state which
    investment the error actually calls for.
    """
    mse = require_positive(mean_squared_error, "mean_squared_error", max_value=1e18)
    mean_bias = require_finite_range(bias, "bias", -1e9, 1e9)
    bias_squared = mean_bias**2
    require_below(bias_squared, "bias squared", mse, "mean_squared_error", allow_equal=True)
    variance = mse - bias_squared
    return verdict_result(
        (bias_squared >= mse * 0.5, "error_mostly_bias_recalibrate"),
        (bias_squared <= mse * 0.1, "error_mostly_variance"),
        ok_state="error_mixed_bias_and_variance",
        bias_share=round(bias_squared / mse, 4),
        variance_share=round(variance / mse, 4),
        rmse=round(math.sqrt(mse), 4),
    )


def trend_significance(
    *,
    slope_per_year: float,
    slope_standard_error: float,
    years_observed: float,
) -> dict[str, Any]:
    """Slope against its standard error.

    A fitted deterioration slope smaller than its
    noise is a story, not a trend. The t-ratio and
    total change over the observed span state
    whether action can rest on the slope.
    """
    slope = require_finite_range(slope_per_year, "slope_per_year", -1e6, 1e6)
    error = require_positive(slope_standard_error, "slope_standard_error", max_value=1e6)
    years = require_positive(years_observed, "years_observed", max_value=1000.0)
    t_ratio = slope / error
    return verdict_result(
        (abs(t_ratio) < 1.0, "slope_within_noise"),
        (abs(t_ratio) < 2.0, "slope_marginally_significant"),
        ok_state="slope_significant",
        t_ratio=round(t_ratio, 4),
        total_change=round(slope * years, 4),
        change_uncertainty=round(error * years, 4),
    )


def level_shift_magnitude(
    *,
    before_mean: float,
    after_mean: float,
    pooled_std: float,
) -> dict[str, Any]:
    """Step change sized in pooled standard deviations.

    Means before and after an intervention differ
    by some amount; in noise units that amount
    states whether the step is a regime change
    or sampling weather.
    """
    before = require_finite_range(before_mean, "before_mean", -1e9, 1e9)
    after = require_finite_range(after_mean, "after_mean", -1e9, 1e9)
    std = require_positive(pooled_std, "pooled_std", max_value=1e9)
    effect = (after - before) / std
    return verdict_result(
        (abs(effect) >= 0.8, "large_level_shift"),
        (abs(effect) >= 0.5, "medium_level_shift"),
        (abs(effect) < 0.2, "shift_within_noise"),
        ok_state="small_level_shift",
        effect_size=round(effect, 4),
        raw_change=round(after - before, 4),
    )


def trend_break_test(
    *,
    slope_before: float,
    slope_after: float,
    difference_standard_error: float,
) -> dict[str, Any]:
    """Slope change across a suspected break date.

    Deterioration that steepens after an event
    is a different asset from one drifting
    steadily. Slope difference against its
    error states whether the break is real.
    """
    before = require_finite_range(slope_before, "slope_before", -1e6, 1e6)
    after = require_finite_range(slope_after, "slope_after", -1e6, 1e6)
    error = require_positive(difference_standard_error, "difference_standard_error", max_value=1e6)
    difference = after - before
    ratio = difference / error
    return verdict_result(
        (abs(ratio) >= 3.0, "trend_break_clear"),
        (abs(ratio) >= 2.0, "trend_break_likely"),
        ok_state="no_clear_trend_break",
        slope_difference=round(difference, 4),
        break_ratio=round(ratio, 4),
    )


def ewma_weight_check(
    *,
    smoothing_share: float,
    shift_size_std: float,
) -> dict[str, Any]:
    """EWMA smoothing against the shift it must catch.

    Heavy smoothing misses small sustained shifts;
    light smoothing cries wolf. Effective memory
    in samples states the trade the chosen
    weight has made.
    """
    smoothing = require_positive(smoothing_share, "smoothing_share", max_value=1.0)
    shift = require_positive(shift_size_std, "shift_size_std", max_value=100.0)
    memory = (2.0 - smoothing) / smoothing
    return verdict_result(
        (smoothing < 0.1 and shift >= 1.0, "smoothing_too_heavy_for_shift"),
        (smoothing > 0.5, "smoothing_light_noisy"),
        ok_state="ewma_weight_workable",
        effective_memory_samples=round(memory, 4),
        steady_state_std_factor=round(math.sqrt(smoothing / (2.0 - smoothing)), 4),
    )


def outlier_share_check(
    *,
    observations: int,
    outliers: int,
    expected_share: float,
) -> dict[str, Any]:
    """Outlier count against the expected share.

    More outliers than the distribution promises
    means the model, not the data, is wrong.
    Observed against expected states the excess.
    """
    count = require_sample_count(observations, "observations")
    flagged = require_count(outliers, "outliers", max_count=10_000_000, min_count=0)
    require_below(flagged, "outliers", count, "observations", allow_equal=True)
    expected = require_share(expected_share, "expected_share")
    observed = flagged / count
    return verdict_result(
        (observed >= expected * 3 and expected > 0, "outliers_triple_expected"),
        (observed >= expected * 2 and expected > 0, "outliers_double_expected"),
        ok_state="outlier_share_as_expected",
        observed_share=round(observed, 4),
        expected_outliers=round(count * expected, 2),
    )


def gap_impact(
    *,
    series_days: int,
    missing_days: int,
    longest_gap_days: int,
) -> dict[str, Any]:
    """Missing data share and longest gap in a series.

    Scattered missing days thin a series; one
    long gap breaks it. Share and longest gap
    state whether trend fitting is honest.
    """
    total = require_population(series_days, "series_days")
    missing = require_count(missing_days, "missing_days", max_count=1_000_000, min_count=0)
    require_below(missing, "missing_days", total, "series_days", allow_equal=True)
    longest = require_count(longest_gap_days, "longest_gap_days", max_count=1_000_000, min_count=0)
    require_below(longest, "longest_gap_days", missing, "missing_days", allow_equal=True)
    share = missing / total
    return verdict_result(
        (longest >= 90, "quarter_year_gap_breaks_series"),
        (share >= 0.25, "quarter_of_series_missing"),
        ok_state="gaps_tolerable",
        missing_share=round(share, 4),
        present_days=total - missing,
    )


def regime_duration(
    *,
    observations_in_regime: int,
    total_observations: int,
    switches: int,
) -> dict[str, Any]:
    """Regime persistence against switching frequency.

    Long regimes with rare switches are states;
    frequent switches are noise wearing labels.
    Mean duration states which.
    """
    in_regime = require_count(
        observations_in_regime, "observations_in_regime", max_count=10_000_000, min_count=0
    )
    total = require_count(total_observations, "total_observations", max_count=10_000_000)
    require_below(
        in_regime, "observations_in_regime", total, "total_observations", allow_equal=True
    )
    changes = require_count(switches, "switches", max_count=10_000_000, min_count=0)
    mean_duration = total / (changes + 1)
    return verdict_result(
        (mean_duration < 3.0, "regimes_too_short_to_name"),
        (in_regime / total >= 0.9, "single_regime_dominates"),
        ok_state="regimes_persistent",
        regime_share=round(in_regime / total, 4),
        mean_duration=round(mean_duration, 4),
    )


def volatility_clustering(
    *,
    high_volatility_periods: int,
    total_periods: int,
    adjacent_high_pairs: int,
) -> dict[str, Any]:
    """High-volatility periods clustering together.

    Volatility that clusters breaks independence
    assumptions in risk models. Adjacent pairs
    against chance states the clustering.
    """
    high = require_count(
        high_volatility_periods, "high_volatility_periods", max_count=1_000_000, min_count=0
    )
    total = require_population(total_periods, "total_periods")
    require_below(high, "high_volatility_periods", total, "total_periods", allow_equal=True)
    pairs = require_count(
        adjacent_high_pairs, "adjacent_high_pairs", max_count=1_000_000, min_count=0
    )
    share = high / total
    expected_pairs = (total - 1) * share * share
    return verdict_result(
        (expected_pairs > 0 and pairs >= expected_pairs * 2, "volatility_clusters_strongly"),
        (share >= 0.5, "half_of_periods_high_volatility"),
        ok_state="volatility_scattered",
        high_share=round(share, 4),
        expected_adjacent_pairs=round(expected_pairs, 4),
    )


def persistence_forecast(
    *,
    current_value: float,
    long_run_mean: float,
    persistence_share: float,
    steps: int,
) -> dict[str, Any]:
    """Mean-reverting forecast from persistence.

    Values far from their long-run mean decay
    back at the persistence rate. Forecast and
    remaining gap state the expected path.
    """
    current = require_finite_range(current_value, "current_value", -1e12, 1e12)
    mean = require_finite_range(long_run_mean, "long_run_mean", -1e12, 1e12)
    persistence = require_share(persistence_share, "persistence_share")
    horizon = require_count(steps, "steps", max_count=10_000)
    forecast = mean + (current - mean) * persistence**horizon
    return verdict_result(
        (persistence >= 0.95, "near_unit_root_persistence"),
        (abs(forecast - mean) >= abs(current - mean) * 0.9, "gap_barely_closes"),
        ok_state="mean_reversion_expected",
        forecast_value=round(forecast, 4),
        remaining_gap=round(forecast - mean, 4),
    )


def half_life_check(
    *,
    persistence_share: float,
    decision_horizon_steps: int,
) -> dict[str, Any]:
    """Shock half-life against decision horizon.

    Shocks outliving the decision horizon must
    be planned around, not waited out. Half-life
    in steps states which.
    """
    persistence = require_positive(persistence_share, "persistence_share", max_value=1.0)
    require_below(persistence, "persistence_share", 1.0, "one")
    horizon = require_count(decision_horizon_steps, "decision_horizon_steps", max_count=100_000)
    half_life = math.log(0.5) / math.log(persistence)
    return verdict_result(
        (half_life > horizon, "shock_outlives_decision_horizon"),
        (half_life < 1.0, "shock_dissipates_immediately"),
        ok_state="shock_decays_within_horizon",
        half_life_steps=round(half_life, 4),
    )


def moving_average_lag(
    *,
    window_periods: int,
    trend_per_period: float,
) -> dict[str, Any]:
    """Lag bias of a moving average in a trend.

    A trailing average trails a rising series
    by half its window. Lag periods and bias
    state how stale the signal is.
    """
    window = require_count(window_periods, "window_periods", max_count=10_000)
    trend = require_finite_range(trend_per_period, "trend_per_period", -1e9, 1e9)
    lag = (window - 1) / 2.0
    return verdict_result(
        (window >= 24, "long_window_heavy_lag"),
        (window >= 12, "window_lags_a_year_of_months"),
        ok_state="lag_modest",
        lag_periods=lag,
        lag_bias=round(lag * trend, 4),
    )


def exponential_smoothing_weight(
    *,
    smoothing_share: float,
    periods_back: int,
) -> dict[str, Any]:
    """Weight left on an old observation.

    Exponential smoothing forgets geometrically.
    Remaining weight states how much history
    still speaks in the forecast.
    """
    alpha = require_share(smoothing_share, "smoothing_share")
    periods = require_count(periods_back, "periods_back", max_count=10_000, min_count=0)
    weight = alpha * (1.0 - alpha) ** periods
    return verdict_result(
        (alpha >= 0.8, "smoothing_chases_noise"),
        (alpha <= 0.05, "smoothing_barely_reacts"),
        ok_state="smoothing_balanced",
        remaining_weight=round(weight, 6),
        effective_memory_periods=round(1.0 / alpha, 4) if alpha else None,
    )


def _variance_strength(component: float, residual: float, field: str) -> float:
    """Component share of component plus residual variance."""
    checked = require_nonnegative(component, field, max_value=1e15)
    noise = require_positive(residual, "residual_variance", max_value=1e15)
    return checked / (checked + noise)


def seasonal_strength(
    *,
    seasonal_variance: float,
    residual_variance: float,
) -> dict[str, Any]:
    """Seasonal variance against residual noise.

    Strong seasonality justifies seasonal
    adjustment; weak seasonality makes it
    noise-fitting. Strength states which.
    """
    strength = _variance_strength(seasonal_variance, residual_variance, "seasonal_variance")
    return verdict_result(
        (strength >= 0.7, "seasonality_dominates"),
        (strength < 0.2, "seasonality_weak"),
        ok_state="seasonality_moderate",
        seasonal_strength=round(strength, 4),
    )


def trend_strength(
    *,
    trend_variance: float,
    residual_variance: float,
) -> dict[str, Any]:
    """Trend variance against residual noise.

    A trend buried in noise cannot be
    extrapolated honestly. Strength states
    whether direction is real.
    """
    strength = _variance_strength(trend_variance, residual_variance, "trend_variance")
    return verdict_result(
        (strength >= 0.7, "trend_dominates_series"),
        (strength < 0.2, "trend_buried_in_noise"),
        ok_state="trend_moderate",
        trend_strength=round(strength, 4),
    )


def forecastability_entropy(
    *,
    spectral_entropy_share: float,
) -> dict[str, Any]:
    """Spectral entropy as forecastability.

    Entropy near one is white noise; no model
    forecasts it. Share states whether
    forecasting effort can pay.
    """
    entropy = require_share(spectral_entropy_share, "spectral_entropy_share")
    return verdict_result(
        (entropy >= 0.9, "series_near_white_noise"),
        (entropy >= 0.7, "series_weakly_forecastable"),
        ok_state="series_forecastable",
        forecastability=round(1.0 - entropy, 4),
    )


def intermittency_check(
    *,
    zero_periods: int,
    total_periods: int,
    average_demand: float,
) -> dict[str, Any]:
    """Intermittent demand zero share.

    Demand that is mostly zeros breaks normal
    forecasting. Zero share states the
    intermittency class.
    """
    zeros = require_count(zero_periods, "zero_periods", max_count=1_000_000, min_count=0)
    total = require_population(total_periods, "total_periods")
    require_below(zeros, "zero_periods", total, "total_periods", allow_equal=True)
    demand = require_nonnegative(average_demand, "average_demand", max_value=1e15)
    share = zeros / total
    return verdict_result(
        (share >= 0.7, "demand_highly_intermittent"),
        (share >= 0.4, "demand_intermittent"),
        ok_state="demand_regular",
        zero_share=round(share, 4),
        average_demand=demand,
    )
