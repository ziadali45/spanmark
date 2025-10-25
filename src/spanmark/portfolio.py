"""Portfolio views: the network sliced by owner, route, age, material."""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date, require_finite_range, state_result


def _with_state(rows: list[dict[str, Any]], state_for: Any) -> list[dict[str, Any]]:
    """Attach each row's verdict state, one shape for every slice."""
    for row in rows:
        row.update(state_result(state_for(row)))
    return rows


def by_owner(store: Store) -> list[dict[str, Any]]:
    return _with_state(
        store.fetch_all(
            """
        SELECT owner, COUNT(*) AS bridges,
               ROUND(SUM(length_m), 2) AS total_length_m,
               SUM(status = 'closed') AS closed_count,
               SUM(status = 'restricted') AS restricted_count,
               MIN(year_built) AS oldest_year
            FROM bridges
            GROUP BY owner
            ORDER BY bridges DESC, owner
            """
        ),
        lambda row: "owner_has_closed_bridges" if row["closed_count"] else "owner_all_open",
    )


def by_route(store: Store) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT route, COUNT(*) AS bridges,
               ROUND(SUM(length_m), 2) AS total_length_m,
               SUM(lanes) AS total_lanes
        FROM bridges
        WHERE status != 'retired'
        GROUP BY route
        ORDER BY route
        """
    )


def age_bands(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    year = parse_date(as_of, "as_of").year
    return store.fetch_all(
        """
        SELECT CASE
                 WHEN ? - year_built < 25 THEN 'under_25'
                 WHEN ? - year_built < 50 THEN '25_to_49'
                 WHEN ? - year_built < 75 THEN '50_to_74'
                 ELSE '75_plus'
               END AS band,
               COUNT(*) AS bridges,
               ROUND(AVG(? - year_built), 1) AS average_age
        FROM bridges
        WHERE status != 'retired'
        GROUP BY band
        ORDER BY MIN(year_built) DESC
        """,
        (year, year, year, year),
    )


def by_material(store: Store) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT material, structure_type, COUNT(*) AS spans,
               ROUND(SUM(length_m), 2) AS total_length_m,
               COUNT(DISTINCT bridge_id) AS bridges
        FROM spans
        GROUP BY material, structure_type
        ORDER BY spans DESC, material, structure_type
        """
    )


def oldest_bridges(store: Store, *, limit: int = 10) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT id, code, name, route, year_built, status, owner
        FROM bridges
        WHERE status != 'retired'
        ORDER BY year_built, code
        LIMIT ?
        """,
        (limit,),
    )


def longest_bridges(store: Store, *, limit: int = 10) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT b.id, b.code, b.name, b.length_m, b.lanes,
               (SELECT COUNT(*) FROM spans s WHERE s.bridge_id = b.id) AS spans
        FROM bridges b
        WHERE b.status != 'retired'
        ORDER BY b.length_m DESC, b.code
        LIMIT ?
        """,
        (limit,),
    )


# Planning life assumed for cohort arithmetic. Bridges outlive
# it routinely; the wave is a budgeting lens, not a demolition
# schedule, and it is stated here so the lens can be argued with.
PLANNING_LIFE_YEARS = 100


def _wave_bucket() -> dict[str, Any]:
    return {"bridges": 0, "deck_area_m2": 0.0, "lane_km": 0.0}


def _wave_add(bucket: dict[str, Any], row: dict[str, Any]) -> None:
    """Add one bridge's deck area and lane-kilometres to a bucket."""
    bucket["bridges"] += 1
    bucket["deck_area_m2"] += float(row["length_m"]) * float(row["width_m"])
    bucket["lane_km"] += float(row["length_m"]) * int(row["lanes"]) / 1_000.0


def _wave_rounded(bucket: dict[str, Any]) -> dict[str, Any]:
    return state_result(
        "wave_bucket_populated" if bucket["bridges"] else "wave_bucket_empty",
        bridges=bucket["bridges"],
        deck_area_m2=round(bucket["deck_area_m2"], 1),
        lane_km=round(bucket["lane_km"], 3),
    )


def replacement_wave(store: Store, *, as_of: str, horizon_years: int = 30) -> dict[str, Any]:
    """Cohorts reaching planning life inside the horizon, by decade.

    Networks built in a boom age in a boom: the replacement
    bill arrives as a wave, not a trickle. Grouping bridges by
    the decade their planning life ends shows the wave's shape
    early enough to fund it, with deck area beside the count
    because one long crossing outweighs a dozen culverts.
    """
    if horizon_years < 1 or horizon_years > 100:
        raise ValidationError("horizon_years must be between 1 and 100")
    start_year = parse_date(as_of, "as_of").year
    end_year = start_year + horizon_years
    rows = store.fetch_all(
        """
        SELECT year_built, length_m, width_m, lanes
        FROM bridges
        WHERE status != 'retired'
        ORDER BY year_built, code
        """
    )
    decades: dict[int, dict[str, Any]] = {}
    overdue = _wave_bucket()
    beyond = 0
    for row in rows:
        ends = int(row["year_built"]) + PLANNING_LIFE_YEARS
        if ends < start_year:
            _wave_add(overdue, row)
        elif ends > end_year:
            beyond += 1
        else:
            _wave_add(decades.setdefault(ends // 10 * 10, _wave_bucket()), row)
    wave = [{"decade": decade, **_wave_rounded(decades[decade])} for decade in sorted(decades)]
    peak = max(wave, key=lambda item: item["deck_area_m2"], default=None)
    overdue_rounded = _wave_rounded(overdue)
    return state_result(
        "bridges_past_planning_life" if overdue_rounded["bridges"] else "wave_within_horizon",
        as_of=as_of,
        horizon_years=horizon_years,
        planning_life_years=PLANNING_LIFE_YEARS,
        already_past_planning_life=overdue_rounded,
        beyond_horizon=beyond,
        peak_decade=peak["decade"] if peak else None,
        wave=wave,
    )


def deck_area_by_status(store: Store) -> list[dict[str, Any]]:
    """Deck area and lane-kilometres carried by each status.

    Counts flatter small bridges; area and lane-kilometres say
    how much carriageway each status actually holds, which is
    the number a closure programme spends.
    """
    rows = store.fetch_all(
        """
        SELECT status,
               COUNT(*) AS bridges,
               ROUND(SUM(length_m * width_m), 1) AS deck_area_m2,
               ROUND(SUM(length_m * lanes) / 1000.0, 3) AS lane_km,
               ROUND(AVG(width_m), 2) AS average_width_m
        FROM bridges
        GROUP BY status
        ORDER BY deck_area_m2 DESC, status
        """
    )
    for row in rows:
        row.update(state_result(f"status_{row['status']}"))
    return rows


def age_profile(
    *,
    mean_age_years: float,
    median_age_years: float,
    share_over_sixty_years: float,
    share_under_twenty_years: float,
    planning_life_years: float,
) -> dict[str, Any]:
    """The shape of a stock's age, not just its average.

    A mean age of forty can describe a stock built steadily
    over eighty years or two booms, one ancient and one
    new, with nothing between. The median beside the mean
    separates those histories: where the mean runs well
    ahead of the median, a long tail of old bridges is
    pulling the average, and renewal demand will arrive as
    that tail reaches planning life together. The shares
    over sixty and under twenty state the two ends
    directly, because a stock with few young bridges has
    stopped renewing itself whatever its average claims,
    and the remaining-life share of the mean bridge says
    how much of the planning horizon the typical structure
    has already spent.
    """
    mean_age = require_finite_range(mean_age_years, "mean_age_years", 0.0, 300.0)
    median_age = require_finite_range(median_age_years, "median_age_years", 0.0, 300.0)
    old_share = require_finite_range(share_over_sixty_years, "share_over_sixty_years", 0.0, 1.0)
    young_share = require_finite_range(
        share_under_twenty_years, "share_under_twenty_years", 0.0, 1.0
    )
    planning_life = require_finite_range(planning_life_years, "planning_life_years", 10.0, 300.0)
    skew_years = mean_age - median_age
    life_spent_share = mean_age / planning_life
    if old_share >= 0.4:
        verdict = "stock_dominated_by_old_cohort"
    elif skew_years >= 10.0:
        verdict = "old_tail_pulls_the_average"
    elif young_share < 0.05:
        verdict = "renewal_has_stalled"
    elif life_spent_share >= 0.6:
        verdict = "mean_bridge_past_mid_life"
    else:
        verdict = "age_profile_balanced"
    return state_result(
        verdict,
        mean_age_years=mean_age,
        median_age_years=median_age,
        skew_years=round(skew_years, 2),
        share_over_sixty_years=old_share,
        share_under_twenty_years=young_share,
        mean_life_spent_share=round(life_spent_share, 4),
    )


def owner_concentration(
    *,
    largest_owner_share: float,
    owners_total: int,
    bridges_without_owner_share: float,
    largest_owner_mean_health: float,
    network_mean_health: float,
) -> dict[str, Any]:
    """Whether ownership concentration is a risk or a relief.

    A network mostly owned by one authority can plan
    coherently and fund from one budget; the same
    concentration means one budget crisis defers the
    whole stock at once. The health gap decides which
    story is true: a dominant owner whose bridges are
    healthier than the network is carrying the average,
    while one whose bridges lag is the average's problem
    with a single address. Bridges with no owner recorded
    outrank both, because an unowned bridge is not
    concentrated or dispersed — it is nobody's renewal
    problem until it is everybody's emergency.
    """
    largest = require_finite_range(largest_owner_share, "largest_owner_share", 0.0, 1.0)
    owners = require_finite_range(float(owners_total), "owners_total", 0.0, 1_000_000.0)
    unowned = require_finite_range(
        bridges_without_owner_share, "bridges_without_owner_share", 0.0, 1.0
    )
    owner_health = require_finite_range(
        largest_owner_mean_health, "largest_owner_mean_health", 0.0, 100.0
    )
    network_health = require_finite_range(network_mean_health, "network_mean_health", 0.0, 100.0)
    health_gap = owner_health - network_health
    if unowned >= 0.05:
        verdict = "bridges_without_recorded_owner"
    elif largest >= 0.6 and health_gap < -5.0:
        verdict = "dominant_owner_lags_network"
    elif largest >= 0.6:
        verdict = "dominant_owner_carries_network"
    elif owners >= 50:
        verdict = "ownership_fragmented_coordination_cost"
    else:
        verdict = "ownership_spread_manageable"
    return state_result(
        verdict,
        largest_owner_share=largest,
        owners_total=int(owners),
        health_gap_points=round(health_gap, 2),
        unowned_share=unowned,
    )


def portfolio_diversity(
    *,
    structure_types: int,
    largest_type_share: float,
    materials: int,
    largest_material_share: float,
    median_age_years: float,
) -> dict[str, Any]:
    """How concentrated the stock is by type, material, and age.

    A network of one structure type ages, fails, and
    needs skills in lockstep; diversity spreads the
    renewal wave and the knowledge risk. Dominant
    type and material shares state the concentration;
    median age states whether diversity is also
    generational or one boom built everything.
    """
    types = require_finite_range(float(structure_types), "structure_types", 0.0, 10_000.0)
    type_share = require_finite_range(largest_type_share, "largest_type_share", 0.0, 1.0)
    material_count = require_finite_range(float(materials), "materials", 0.0, 10_000.0)
    material_share = require_finite_range(
        largest_material_share, "largest_material_share", 0.0, 1.0
    )
    median_age = require_finite_range(median_age_years, "median_age_years", 0.0, 1_000.0)
    if type_share >= 0.8 and material_share >= 0.8:
        verdict = "one_type_one_material_lockstep_stock"
    elif type_share >= 0.8:
        verdict = "single_type_dominates_stock"
    elif material_share >= 0.8:
        verdict = "single_material_dominates_stock"
    elif types >= 8 and material_count >= 5:
        verdict = "stock_genuinely_diverse"
    else:
        verdict = "portfolio_diversity_ordinary"
    return state_result(
        verdict,
        structure_types=int(types),
        largest_type_share=type_share,
        materials=int(material_count),
        largest_material_share=material_share,
        median_age_years=median_age,
    )
