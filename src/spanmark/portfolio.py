"""Portfolio views: the network sliced by owner, route, age, material."""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date


def by_owner(store: Store) -> list[dict[str, Any]]:
    return store.fetch_all(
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
    overdue = {"bridges": 0, "deck_area_m2": 0.0, "lane_km": 0.0}
    beyond = 0
    for row in rows:
        ends = int(row["year_built"]) + PLANNING_LIFE_YEARS
        area = float(row["length_m"]) * float(row["width_m"])
        lane_km = float(row["length_m"]) * int(row["lanes"]) / 1_000.0
        if ends < start_year:
            overdue["bridges"] += 1
            overdue["deck_area_m2"] += area
            overdue["lane_km"] += lane_km
        elif ends > end_year:
            beyond += 1
        else:
            decade = ends // 10 * 10
            bucket = decades.setdefault(
                decade, {"decade": decade, "bridges": 0, "deck_area_m2": 0.0, "lane_km": 0.0}
            )
            bucket["bridges"] += 1
            bucket["deck_area_m2"] += area
            bucket["lane_km"] += lane_km
    wave = []
    for decade in sorted(decades):
        bucket = decades[decade]
        wave.append(
            {
                "decade": decade,
                "bridges": bucket["bridges"],
                "deck_area_m2": round(bucket["deck_area_m2"], 1),
                "lane_km": round(bucket["lane_km"], 3),
            }
        )
    peak = max(wave, key=lambda item: item["deck_area_m2"], default=None)
    return {
        "as_of": as_of,
        "horizon_years": horizon_years,
        "planning_life_years": PLANNING_LIFE_YEARS,
        "already_past_planning_life": {
            "bridges": overdue["bridges"],
            "deck_area_m2": round(overdue["deck_area_m2"], 1),
            "lane_km": round(overdue["lane_km"], 3),
        },
        "beyond_horizon": beyond,
        "peak_decade": peak["decade"] if peak else None,
        "wave": wave,
    }


def deck_area_by_status(store: Store) -> list[dict[str, Any]]:
    """Deck area and lane-kilometres carried by each status.

    Counts flatter small bridges; area and lane-kilometres say
    how much carriageway each status actually holds, which is
    the number a closure programme spends.
    """
    return store.fetch_all(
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
