"""Traffic exposure: counts, growth, and load exposure per bridge."""

from __future__ import annotations

import math
from typing import Any

from spanmark.store import Store
from spanmark.validation import (
    DAYS_PER_YEAR,
    parse_date,
    require_choice,
    require_finite_range,
    require_int_range,
    require_nonnegative,
    require_percent,
    require_positive,
    require_share,
    verdict_result,
)

COUNT_METHODS = ("automatic", "manual", "estimate")


def _trucks_pct(trucks_pct: float) -> float:
    """Truck share of traffic as a percent, bounded once for count and exposure."""
    return require_percent(trucks_pct, "trucks_pct")


def _growth_pct(annual_growth_pct: float) -> float:
    """Annual traffic growth percent, bounded once for forecast and reliability."""
    return require_finite_range(annual_growth_pct, "annual_growth_pct", -20.0, 20.0)


def record_count(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    counted_on: str,
    vehicles_per_day: int,
    trucks_pct: float,
    method: str,
) -> dict[str, Any]:
    trucks = _trucks_pct(trucks_pct)
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "counted_on": parse_date(counted_on, "counted_on").isoformat(),
        "vehicles_per_day": require_int_range(vehicles_per_day, "vehicles_per_day", 0, 2_000_000),
        "trucks_pct": trucks,
        "method": require_choice(method, "method", COUNT_METHODS),
    }
    with store.transaction():
        store.require_row("bridges", bridge_id)
        detail = str(vehicles_per_day)
        return store.create_row("traffic_counts", values, actor, "traffic_count", detail, "count")


def latest_count(store: Store, bridge_id: int) -> dict[str, Any] | None:
    store.require_row("bridges", bridge_id)
    return store.fetch_one(
        "SELECT * FROM traffic_counts WHERE bridge_id = ? "
        "ORDER BY counted_on DESC, id DESC LIMIT 1",
        (bridge_id,),
    )


def exposure(store: Store, bridge_id: int) -> dict[str, Any]:
    """Daily truck crossings from the latest count, or an explicit gap."""
    bridge = store.require_row("bridges", bridge_id)
    latest = latest_count(store, bridge_id)
    if latest is None:
        return verdict_result(
            ok_state="traffic_not_counted",
            bridge_id=bridge_id,
            bridge_code=bridge["code"],
            counted=False,
            trucks_per_day=None,
        )
    trucks = round(int(latest["vehicles_per_day"]) * float(latest["trucks_pct"]) / 100.0, 1)
    return verdict_result(
        ok_state="traffic_exposure_counted",
        bridge_id=bridge_id,
        bridge_code=bridge["code"],
        counted=True,
        counted_on=latest["counted_on"],
        vehicles_per_day=latest["vehicles_per_day"],
        trucks_pct=latest["trucks_pct"],
        trucks_per_day=trucks,
    )


def busiest_bridges(store: Store, *, limit: int = 10) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT b.id, b.code, b.route, t.vehicles_per_day, t.trucks_pct,
               t.counted_on
        FROM bridges b
        JOIN traffic_counts t ON t.id = (
            SELECT t2.id FROM traffic_counts t2
            WHERE t2.bridge_id = b.id
            ORDER BY t2.counted_on DESC, t2.id DESC LIMIT 1
        )
        ORDER BY t.vehicles_per_day DESC, b.code
        LIMIT ?
        """,
        (limit,),
    )


def count_growth(store: Store, bridge_id: int) -> dict[str, Any]:
    """Change between first and latest count, annualised."""
    store.require_row("bridges", bridge_id)
    rows = store.rows("traffic_counts", "counted_on, id", "bridge_id = ?", (bridge_id,))
    if len(rows) < 2:
        return verdict_result(
            ok_state="growth_needs_two_counts",
            bridge_id=bridge_id,
            counts=len(rows),
            growth_pct=None,
        )
    first, last = rows[0], rows[-1]
    years = (
        parse_date(str(last["counted_on"]), "counted_on")
        - parse_date(str(first["counted_on"]), "counted_on")
    ).days / DAYS_PER_YEAR
    if years <= 0 or int(first["vehicles_per_day"]) == 0:
        return verdict_result(
            ok_state="growth_not_measurable",
            bridge_id=bridge_id,
            counts=len(rows),
            growth_pct=None,
        )
    total = (
        100.0
        * (int(last["vehicles_per_day"]) - int(first["vehicles_per_day"]))
        / int(first["vehicles_per_day"])
    )
    return verdict_result(
        (total > 0, "traffic_growing"),
        ok_state="traffic_flat_or_falling",
        bridge_id=bridge_id,
        counts=len(rows),
        years=round(years, 2),
        growth_pct=round(total, 2),
        annual_growth_pct=round(total / years, 2),
    )


# Standard axle load for equivalent single axle load arithmetic,
# kilonewtons; damage scales with the fourth power of load.
STANDARD_AXLE_KN = 80.0


def axle_damage_factor(axle_load_kn: float) -> float:
    """Pavement and deck damage of one axle, in standard axles.

    The fourth-power law is why one overloaded axle out-damages
    a convoy of cars: double the load, sixteen times the wear.
    """
    load = require_positive(axle_load_kn, "axle_load_kn", max_value=1_000.0)
    return round((load / STANDARD_AXLE_KN) ** 4, 4)


def daily_esals(
    *,
    vehicles_per_day: int,
    trucks_pct: float,
    axles_per_truck: float,
    mean_axle_load_kn: float,
) -> dict[str, Any]:
    """Equivalent standard axles a day of traffic applies.

    Cars contribute almost nothing; the truck share, its axle
    count, and its axle loads decide how fast the deck surface
    and fatigue details spend their lives.
    """
    vehicles = require_int_range(vehicles_per_day, "vehicles_per_day", 0, 2_000_000)
    trucks = _trucks_pct(trucks_pct)
    axles = require_positive(axles_per_truck, "axles_per_truck", max_value=12.0)
    trucks_per_day = vehicles * trucks / 100.0
    esals = trucks_per_day * axles * axle_damage_factor(mean_axle_load_kn)
    return verdict_result(
        ok_state="axle_exposure_stated",
        vehicles_per_day=vehicles,
        trucks_per_day=round(trucks_per_day, 2),
        axle_damage_factor=axle_damage_factor(mean_axle_load_kn),
        daily_esals=round(esals, 2),
        annual_esals=round(esals * 365.0, 2),
    )


def forecast_vehicles_per_day(
    *,
    current_vehicles_per_day: int,
    annual_growth_pct: float,
    years: float,
) -> int:
    """Compound traffic growth to a future year.

    Growth compounds: two percent a year is a fifth more
    traffic in a decade, and fatigue and surfacing lives
    sized on today's count expire early against it.
    """
    current = require_int_range(current_vehicles_per_day, "current_vehicles_per_day", 0, 2_000_000)
    growth = _growth_pct(annual_growth_pct)
    horizon = require_nonnegative(years, "years", max_value=100.0)
    forecast: int = round(float(current) * (1.0 + growth / 100.0) ** horizon)
    return forecast


def count_reliability(
    *,
    count_age_years: float,
    count_duration_days: float,
    seasonal_factor_applied: int,
    method_is_automatic: int,
    annual_growth_pct: float,
) -> dict[str, Any]:
    """Whether a traffic count still describes the bridge.

    Exposure arithmetic is only as honest as the count
    underneath it. A week-long automatic count from last
    year, seasonally adjusted, is a measurement; a
    one-day manual count from a decade ago is a memory
    with a number attached, and on a route growing three
    percent a year it understates today's traffic by a
    third before any other error is considered. The
    reliability score weighs age against growth — an old
    count on a stable route ages gracefully — duration
    against the weekly cycle it must average over, and
    method, because estimates entered to fill a field
    have a way of being quoted later as counts. Where
    the score is low, the honest output is a recount
    instruction, not a wider confidence interval nobody
    reads.
    """
    age = require_nonnegative(count_age_years, "count_age_years", max_value=60.0)
    duration = require_nonnegative(count_duration_days, "count_duration_days", max_value=366.0)
    seasonal = require_int_range(seasonal_factor_applied, "seasonal_factor_applied", 0, 1)
    automatic = require_int_range(method_is_automatic, "method_is_automatic", 0, 1)
    growth = _growth_pct(annual_growth_pct)
    drift_share = abs((1.0 + growth / 100.0) ** age - 1.0)
    age_score = max(0.0, 1.0 - drift_share)
    duration_score = min(duration / 7.0, 1.0)
    method_score = 1.0 if automatic else 0.5
    seasonal_score = 1.0 if seasonal or duration >= 30.0 else 0.6
    score = 0.4 * age_score + 0.25 * duration_score + 0.2 * method_score + 0.15 * seasonal_score
    return verdict_result(
        (score >= 0.85, "count_reliable_for_exposure"),
        (drift_share >= 0.25, "count_stale_against_growth_recount"),
        (score >= 0.6, "count_usable_with_caution"),
        ok_state="count_too_weak_recount",
        reliability_score=round(score, 4),
        traffic_drift_share=round(drift_share, 4),
        count_age_years=age,
    )


def heavy_vehicle_burden(
    *,
    trucks_per_day: float,
    vehicles_per_day: float,
    mean_truck_axles: float,
    overloaded_share: float,
    design_esals_per_day: float,
    actual_esals_per_day: float,
) -> dict[str, Any]:
    """Whether heavy traffic is consuming the bridge as designed.

    Damage grows with the fourth power of axle load,
    so a small overloaded share does most of the harm
    and truck counts alone understate it. Comparing
    actual equivalent axles against the design figure
    states the consumption rate directly: a bridge
    carrying twice its design ESALs is spending its
    fatigue life at double speed whatever its condition
    score says today. The overloaded share then says
    whether enforcement or strengthening is the honest
    remedy — a design exceedance caused by illegal
    loads is an enforcement failure wearing an
    engineering costume.
    """
    trucks = require_nonnegative(trucks_per_day, "trucks_per_day", max_value=1_000_000.0)
    vehicles = require_positive(vehicles_per_day, "vehicles_per_day", max_value=10_000_000.0)
    axles = require_nonnegative(mean_truck_axles, "mean_truck_axles", max_value=20.0)
    overloaded = require_share(overloaded_share, "overloaded_share")
    design = require_positive(design_esals_per_day, "design_esals_per_day", max_value=10_000_000.0)
    actual = require_nonnegative(
        actual_esals_per_day, "actual_esals_per_day", max_value=10_000_000.0
    )
    consumption = actual / design
    truck_share = trucks / vehicles
    return verdict_result(
        (
            consumption >= 2.0 and overloaded >= 0.1,
            "overloading_consuming_fatigue_life_enforce",
        ),
        (consumption >= 2.0, "design_traffic_doubled_strengthen_or_reassess"),
        (consumption >= 1.25, "heavy_traffic_above_design"),
        (overloaded >= 0.2, "overload_share_high_despite_design_headroom"),
        ok_state="heavy_traffic_within_design",
        truck_share=round(truck_share, 4),
        mean_truck_axles=axles,
        design_consumption_ratio=round(consumption, 4),
        overloaded_share=overloaded,
    )


def traffic_growth_risk(
    *,
    current_vehicles_per_day: float,
    annual_growth_share: float,
    capacity_vehicles_per_day: float,
    freight_growth_share: float,
    years_to_capacity_planned: float,
) -> dict[str, Any]:
    """When growth consumes the capacity the bridge carries.

    Compounding growth against fixed capacity
    states the saturation year; freight growth
    above total growth states the fatigue clock
    running faster than the congestion clock.
    Planned years state whether anyone has priced
    the date.
    """
    current = require_finite_range(
        current_vehicles_per_day, "current_vehicles_per_day", 1.0, 10_000_000.0
    )
    growth = require_finite_range(annual_growth_share, "annual_growth_share", -0.5, 1.0)
    capacity = require_finite_range(
        capacity_vehicles_per_day, "capacity_vehicles_per_day", 1.0, 10_000_000.0
    )
    freight = require_finite_range(freight_growth_share, "freight_growth_share", -0.5, 1.0)
    planned = require_nonnegative(
        years_to_capacity_planned, "years_to_capacity_planned", max_value=1_000.0
    )
    if growth > 0 and capacity > current:
        years = math.log(capacity / current) / math.log(1.0 + growth)
    elif capacity <= current:
        years = 0.0
    else:
        years = 999.0
    return verdict_result(
        (years == 0.0, "already_at_capacity"),
        (freight >= growth * 2.0 and freight > 0, "freight_outgrowing_traffic_fatigue_first"),
        (years < planned, "saturation_before_planned_date"),
        (years <= 10.0, "capacity_consumed_within_decade"),
        ok_state="growth_within_capacity",
        years_to_capacity=round(years, 2),
        utilisation_share=round(current / capacity, 4),
        freight_growth_share=freight,
    )
