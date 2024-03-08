"""Portfolio views: the network sliced by owner, route, age, material."""

from __future__ import annotations

from typing import Any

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
