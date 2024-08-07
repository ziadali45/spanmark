"""Forward planning: budget burn, closure calendar, due digest."""

from __future__ import annotations

import calendar
from datetime import timedelta
from typing import Any

from spanmark import budgets, inspections, ratings
from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date, require_window


def budget_burn(store: Store, *, fiscal_year: int, as_of: str) -> list[dict[str, Any]]:
    """Utilisation against the share of the fiscal year elapsed.

    A budget 80% spent in March is a different problem from one 80%
    spent in November; burn ratio makes that comparison explicit.
    """
    day = parse_date(as_of, "as_of")
    if day.year != fiscal_year:
        raise ValidationError("as_of must fall inside the fiscal year")
    days_in_year = 366 if calendar.isleap(fiscal_year) else 365
    elapsed_pct = round(100.0 * day.timetuple().tm_yday / days_in_year, 2)
    rows = budgets.budget_utilisation(store, fiscal_year=fiscal_year)
    for row in rows:
        row["elapsed_pct"] = elapsed_pct
        row["burn_ratio"] = (
            round(float(row["utilisation_pct"]) / elapsed_pct, 3) if elapsed_pct else None
        )
        row["over_pace"] = bool(row["burn_ratio"] and float(row["burn_ratio"]) > 1.0)
    return rows


def closure_calendar(store: Store, *, starts_on: str, ends_on: str) -> list[dict[str, Any]]:
    starts, ends = require_window(starts_on, ends_on)
    return store.fetch_all(
        """
        SELECT c.id, b.code AS bridge_code, b.route, c.kind,
               c.starts_on, c.ends_on, c.status, c.reason,
               CAST(julianday(c.ends_on) - julianday(c.starts_on) + 1 AS INTEGER)
                   AS days
        FROM closures c JOIN bridges b ON b.id = c.bridge_id
        WHERE c.status IN ('planned', 'active')
          AND c.starts_on <= ? AND c.ends_on >= ?
        ORDER BY c.starts_on, b.code
        """,
        (ends.isoformat(), starts.isoformat()),
    )


def route_closure_days(store: Store, *, starts_on: str, ends_on: str) -> list[dict[str, Any]]:
    """Planned closure-days per route in a window, clipped to it."""
    starts, ends = require_window(starts_on, ends_on)
    return store.fetch_all(
        """
        SELECT b.route, COUNT(*) AS closures,
               SUM(CAST(julianday(MIN(c.ends_on, ?))
                        - julianday(MAX(c.starts_on, ?)) + 1 AS INTEGER))
                   AS closure_days
        FROM closures c JOIN bridges b ON b.id = c.bridge_id
        WHERE c.status IN ('planned', 'active')
          AND c.starts_on <= ? AND c.ends_on >= ?
        GROUP BY b.route
        ORDER BY closure_days DESC, b.route
        """,
        (ends.isoformat(), starts.isoformat(), ends.isoformat(), starts.isoformat()),
    )


def due_digest(store: Store, *, as_of: str, horizon_days: int = 90) -> dict[str, Any]:
    """Everything falling due inside the horizon, in one answer."""
    if horizon_days < 0 or horizon_days > 730:
        raise ValidationError("horizon_days must be between 0 and 730")
    day = parse_date(as_of, "as_of")
    horizon = (day + timedelta(days=horizon_days)).isoformat()
    overdue = inspections.overdue_inspections(store, as_of=day.isoformat())
    upcoming = store.fetch_all(
        """
        SELECT i.id, b.code AS bridge_code, i.kind, i.due_on, i.inspector
        FROM inspections i JOIN bridges b ON b.id = i.bridge_id
        WHERE i.status IN ('scheduled', 'in_progress')
          AND i.due_on >= ? AND i.due_on <= ?
        ORDER BY i.due_on, i.id
        """,
        (day.isoformat(), horizon),
    )
    expiring = ratings.expiring_ratings(store, as_of=day.isoformat(), within_days=horizon_days)
    insurance = store.fetch_all(
        """
        SELECT id, code, name, insurance_expiry FROM contractors
        WHERE active = 1 AND insurance_expiry >= ? AND insurance_expiry <= ?
        ORDER BY insurance_expiry, code
        """,
        (day.isoformat(), horizon),
    )
    return {
        "as_of": day.isoformat(),
        "horizon_days": horizon_days,
        "overdue_inspections": overdue,
        "upcoming_inspections": upcoming,
        "expiring_ratings": expiring,
        "expiring_insurance": insurance,
        "attention_count": len(overdue) + len(expiring) + len(insurance),
    }


def costed_by_year(
    items: list[dict[str, Any]], due_key: str, cents_key: str
) -> tuple[int, dict[str, int]]:
    """Total and per-due-year cost of a renewal programme.

    Bearings, coatings, and later component registers all present
    the same shape: items with a due date and a planning cost,
    grouped by the year the money falls in.
    """
    by_year: dict[str, int] = {}
    for item in items:
        year = str(item[due_key])[:4]
        by_year[year] = by_year.get(year, 0) + int(item[cents_key])
    return sum(int(item[cents_key]) for item in items), dict(sorted(by_year.items()))


def programme_summary(
    as_of: str,
    horizon_years: int,
    due_key: str,
    due: list[dict[str, Any]],
    total_cents: int,
    by_year_cents: dict[str, int],
) -> dict[str, Any]:
    """Renewal programme answer shape shared by component registers.

    Each register names its own due count (bearings, zones,
    systems) but the horizon, money, and item list mean the same
    thing in every programme, so they are assembled once here.
    """
    return {
        "as_of": as_of,
        "horizon_years": horizon_years,
        due_key: len(due),
        "total_cents": total_cents,
        "by_year_cents": by_year_cents,
        "items": due,
    }
