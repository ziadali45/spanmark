"""Data-quality checks over the register.

Each check is one set-based query returning the offending records.
Checks find gaps the write path cannot prevent: a bridge with no
spans yet, a rating about to lapse, an element never inspected.
A clean run returns an empty list per check, which is an answer,
not an absence of one.
"""

from __future__ import annotations

from typing import Any

from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_count,
    require_finite_range,
    require_population,
    require_sample_count,
    require_share,
    rows_with_state,
    verdict_result,
)


def bridges_without_spans(store: Store) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT b.id, b.code, b.name FROM bridges b
        WHERE b.status != 'retired'
          AND NOT EXISTS (SELECT 1 FROM spans s WHERE s.bridge_id = b.id)
        ORDER BY b.code
        """
    )


def spans_without_elements(store: Store) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT s.id, s.number, b.code AS bridge_code FROM spans s
        JOIN bridges b ON b.id = s.bridge_id
        WHERE NOT EXISTS (SELECT 1 FROM elements e WHERE e.span_id = s.id)
        ORDER BY b.code, s.number
        """
    )


def bridges_without_current_rating(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    day = parse_date(as_of, "as_of").isoformat()
    return store.fetch_all(
        """
        SELECT b.id, b.code, b.name FROM bridges b
        WHERE b.status IN ('open', 'restricted')
          AND NOT EXISTS (
              SELECT 1 FROM load_ratings r
              WHERE r.bridge_id = b.id
                AND r.effective_on <= ? AND r.expires_on >= ?
          )
        ORDER BY b.code
        """,
        (day, day),
    )


def elements_never_inspected(store: Store) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT e.id, e.kind, s.number AS span_number, b.code AS bridge_code
        FROM elements e
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        WHERE b.status != 'retired'
          AND NOT EXISTS (SELECT 1 FROM findings f WHERE f.element_id = e.id)
        ORDER BY b.code, s.number, e.kind
        """
    )


def stale_open_defects(store: Store, *, as_of: str, days: int = 365) -> list[dict[str, Any]]:
    day = parse_date(as_of, "as_of").isoformat()
    return store.fetch_all(
        """
        SELECT d.id, d.category, d.severity, d.discovered_on,
               CAST(julianday(?) - julianday(d.discovered_on) AS INTEGER) AS age_days,
               b.code AS bridge_code
        FROM defects d
        JOIN elements e ON e.id = d.element_id
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        WHERE d.status = 'open'
          AND julianday(?) - julianday(d.discovered_on) > ?
        ORDER BY age_days DESC, d.id
        """,
        (day, day, days),
    )


# Component registers whose state rests on readings: register name,
# table, readings table, and the reading foreign key. Barriers are
# absent because impact records are events, not measurements; a
# barrier with no impacts is healthy, not unmeasured.
_READING_REGISTERS = (
    ("joint", "expansion_joints", "joint_readings", "joint_id"),
    ("bearing", "bearings", "bearing_readings", "bearing_id"),
    ("coating", "coatings", "coating_readings", "coating_id"),
    ("drainage", "drainage_assets", "drainage_readings", "drainage_id"),
    ("cable", "stay_cables", "cable_readings", "cable_id"),
    ("fatigue", "fatigue_details", "crack_readings", "detail_id"),
    ("cathodic", "cathodic_systems", "cathodic_readings", "system_id"),
    ("seismic", "seismic_devices", "seismic_readings", "device_id"),
    ("tendon", "tendons", "tendon_readings", "tendon_id"),
    ("settlement", "settlement_points", "settlement_readings", "point_id"),
    ("surfacing", "surfacing_layers", "surfacing_readings", "layer_id"),
    ("fender", "fenders", "fender_readings", "fender_id"),
    ("anchor", "ground_anchors", "anchor_readings", "anchor_id"),
    ("sensor", "sensors", "sensor_readings", "sensor_id"),
    ("lighting", "lighting_units", "lighting_readings", "unit_id"),
    ("dehumidification", "dehumidification_systems", "dehumidification_readings", "system_id"),
    ("access", "access_units", "access_readings", "unit_id"),
)


def _identity_select(register: str) -> str:
    """Identity columns every component quality branch starts with."""
    return f"SELECT '{register}' AS register, c.id AS component_id, c.code, b.code AS bridge_code "


def components_without_readings(store: Store) -> list[dict[str, Any]]:
    """In-service components that have never been measured.

    Their assessments report no_reading, which is honest, but a
    register full of unmeasured components is a data gap planning
    should see in one list rather than register by register.
    """
    branches = [
        _identity_select(register) + f"FROM {table} c JOIN bridges b ON b.id = c.bridge_id "
        "WHERE c.status = 'in_service' AND NOT EXISTS "
        f"(SELECT 1 FROM {readings} r WHERE r.{foreign_key} = c.id)"
        for register, table, readings, foreign_key in _READING_REGISTERS
    ]
    return rows_with_state(
        store.fetch_all(" UNION ALL ".join(branches) + " ORDER BY 4, 1, 3"),
        lambda row: "component_never_measured",
    )


def stale_component_readings(store: Store, *, as_of: str, days: int = 730) -> list[dict[str, Any]]:
    """Components whose newest reading is older than the limit.

    A trend or assessment built on a years-old measurement looks
    current in every list; this check names the ones whose data
    has quietly aged out. Two years is the default because most
    component readings ride the routine inspection cycle.
    """
    day = parse_date(as_of, "as_of").isoformat()
    branches = []
    params: list[Any] = []
    for register, table, readings, foreign_key in _READING_REGISTERS:
        branches.append(
            _identity_select(register) + ", MAX(r.measured_on) AS latest_on, "
            "CAST(julianday(?) - julianday(MAX(r.measured_on)) AS INTEGER) AS age_days "
            f"FROM {table} c JOIN bridges b ON b.id = c.bridge_id "
            f"JOIN {readings} r ON r.{foreign_key} = c.id "
            "WHERE c.status = 'in_service' GROUP BY c.id "
            "HAVING julianday(?) - julianday(MAX(r.measured_on)) > ?"
        )
        params.extend([day, day, days])
    sql = " UNION ALL ".join(branches) + " ORDER BY 6 DESC, 1, 3"
    return store.fetch_all(sql, params)


def quality_report(store: Store, *, as_of: str) -> dict[str, Any]:
    checks = {
        "bridges_without_spans": bridges_without_spans(store),
        "spans_without_elements": spans_without_elements(store),
        "bridges_without_current_rating": bridges_without_current_rating(store, as_of=as_of),
        "elements_never_inspected": elements_never_inspected(store),
        "stale_open_defects": stale_open_defects(store, as_of=as_of),
        "components_without_readings": components_without_readings(store),
        "stale_component_readings": stale_component_readings(store, as_of=as_of),
    }
    issue_count = sum(len(rows) for rows in checks.values())
    return verdict_result(
        (issue_count == 0, "register_clean"),
        ok_state="register_has_quality_issues",
        as_of=as_of,
        issue_count=issue_count,
        checks={name: len(rows) for name, rows in checks.items()},
        details=checks,
    )


def completeness_score(
    *,
    records_total: int,
    records_complete: int,
    records_stale: int,
    critical_share_of_incomplete: float,
) -> dict[str, Any]:
    """One number for how much of the register can be trusted.

    Completeness alone flatters a register whose missing
    records are exactly the critical bridges, and freshness
    alone flatters one that is complete but ancient. The
    score starts from the complete share, discounts stale
    records at half weight because an old measurement still
    bounds the truth, and then applies the criticality
    penalty: incomplete records on critical structures
    cost double, because planning blind there is where the
    register's silence does damage.
    """
    total = require_sample_count(records_total, "records_total")
    complete = require_count(
        records_complete, "records_complete", max_count=10_000_000, min_count=0
    )
    stale = require_count(records_stale, "records_stale", max_count=10_000_000, min_count=0)
    critical_share = require_share(critical_share_of_incomplete, "critical_share_of_incomplete")
    incomplete = total - complete
    usable = complete - 0.5 * stale
    penalty = incomplete * critical_share
    score = max(0.0, (usable - penalty) / total)
    return verdict_result(
        (score >= 0.95, "register_trustworthy"),
        (score >= 0.85, "register_usable_with_gaps"),
        (score >= 0.7, "register_gaps_distort_planning"),
        ok_state="register_not_fit_for_planning",
        completeness_score=round(score, 4),
        complete_share=round(complete / total, 4),
        stale_share=round(stale / total, 4),
        incomplete_records=incomplete,
        critical_incomplete_records=round(incomplete * critical_share),
    )


def issue_ageing(
    *,
    issues_open: int,
    issues_closed_last_period: int,
    issues_opened_last_period: int,
    median_issue_age_days: float,
    oldest_issue_days: float,
) -> dict[str, Any]:
    """Whether data-quality debt is being paid or refinanced.

    A quality report that lists the same count every
    quarter can mean two opposite things: a stable
    residue being worked at the rate new issues arrive,
    or a frozen list nobody touches while new issues
    replace closed ones by coincidence. The flow decides:
    closures against openings states whether the stock
    is shrinking, and the median age states whether the
    stock is the same issues ageing in place. An oldest
    issue measured in years is its own verdict — some
    record has been wrong since before the current
    programme was planned from it, and every decision
    that read it inherited the error.
    """
    open_count = require_count(issues_open, "issues_open", max_count=10_000_000, min_count=0)
    closed = require_count(
        issues_closed_last_period, "issues_closed_last_period", max_count=10_000_000, min_count=0
    )
    opened = require_count(
        issues_opened_last_period, "issues_opened_last_period", max_count=10_000_000, min_count=0
    )
    median_age = require_finite_range(
        median_issue_age_days, "median_issue_age_days", 0.0, 100_000.0
    )
    oldest = require_finite_range(oldest_issue_days, "oldest_issue_days", 0.0, 100_000.0)
    net = opened - closed
    return verdict_result(
        (oldest >= 1_095.0, "quality_issue_over_three_years_old"),
        (net > 0 and median_age > 365.0, "quality_debt_growing_and_ageing"),
        (net > 0, "quality_issues_arriving_faster_than_closed"),
        (open_count == 0, "no_open_quality_issues"),
        ok_state="quality_debt_shrinking",
        issues_open=open_count,
        net_change_last_period=net,
        median_age_years=round(median_age / 365.0, 2),
        oldest_issue_years=round(oldest / 365.0, 2),
    )


def duplicate_record_risk(
    *,
    bridges_total: int,
    bridges_sharing_name_route: int,
    bridges_within_100m: int,
    codes_reused_after_retirement: int,
    merged_records_last_year: int,
) -> dict[str, Any]:
    """Whether the register counts some bridges twice.

    Duplicate records split a bridge's history between
    two identities, so neither shows the full defect
    record and both look healthier than the structure
    is. Same name on the same route and near-identical
    coordinates are the usual fingerprints; reused
    codes after retirement corrupt history joins
    instead. Merges last year state whether anyone is
    cleaning up, because duplicates found but never
    merged are a known error carried in every total.
    """
    total = require_finite_range(float(bridges_total), "bridges_total", 1.0, 1_000_000.0)
    sharing = require_finite_range(
        float(bridges_sharing_name_route), "bridges_sharing_name_route", 0.0, 1_000_000.0
    )
    near = require_finite_range(float(bridges_within_100m), "bridges_within_100m", 0.0, 1_000_000.0)
    reused = require_finite_range(
        float(codes_reused_after_retirement), "codes_reused_after_retirement", 0.0, 1_000_000.0
    )
    merged = require_finite_range(
        float(merged_records_last_year), "merged_records_last_year", 0.0, 1_000_000.0
    )
    suspect_share = max(sharing, near) / total
    return verdict_result(
        (reused > 0, "codes_reused_history_joins_corrupt"),
        (suspect_share >= 0.05, "duplicate_bridges_likely_split_histories"),
        (suspect_share > 0 and merged == 0, "suspected_duplicates_never_merged"),
        (merged > 0, "duplicates_being_merged"),
        ok_state="no_duplicate_signals",
        suspect_duplicate_share=round(suspect_share, 4),
        codes_reused=int(reused),
        merged_records_last_year=int(merged),
    )


def data_freshness_profile(
    *,
    records_total: int,
    records_updated_last_year: int,
    median_record_age_years: float,
    fields_with_source_share: float,
    automated_feed_share: float,
) -> dict[str, Any]:
    """How current the register's picture of itself is.

    A register updated in bursts before audits is a
    photograph album, not a monitor. Updated share
    and median age state currency; sourced fields
    state whether values can be checked; automated
    feeds state whether freshness survives staff
    turnover.
    """
    total = require_finite_range(float(records_total), "records_total", 1.0, 100_000_000.0)
    updated = require_finite_range(
        float(records_updated_last_year), "records_updated_last_year", 0.0, 100_000_000.0
    )
    median_age = require_finite_range(
        median_record_age_years, "median_record_age_years", 0.0, 1_000.0
    )
    sourced = require_share(fields_with_source_share, "fields_with_source_share")
    automated = require_share(automated_feed_share, "automated_feed_share")
    updated_share = updated / total
    return verdict_result(
        (median_age >= 5.0, "median_record_half_decade_old"),
        (updated_share < 0.1, "register_barely_updated"),
        (sourced < 0.5, "half_the_fields_unsourced"),
        (automated >= 0.5, "freshness_automated_and_sourced"),
        ok_state="data_freshness_ordinary",
        updated_last_year_share=round(updated_share, 4),
        median_record_age_years=median_age,
        fields_with_source_share=sourced,
    )


def field_completeness(
    *,
    fields_populated: int,
    fields_total: int,
    critical_fields_missing: int,
) -> dict[str, Any]:
    """Populated fields against the schema.

    Completeness with critical fields missing
    is false comfort. Share and critical gaps
    state real completeness.
    """
    populated = require_population(fields_populated, "fields_populated")
    total = require_population(fields_total, "fields_total")
    missing = require_count(
        critical_fields_missing, "critical_fields_missing", max_count=1_000_000, min_count=0
    )
    share = populated / total
    return verdict_result(
        (missing > 0, "critical_fields_missing"),
        (share < 0.9, "fields_incomplete"),
        ok_state="fields_complete",
        completeness_share=round(share, 4),
        missing_fields=total - populated,
    )


def outlier_record_share(
    *,
    outlier_records: int,
    total_records: int,
    confirmed_errors: int,
) -> dict[str, Any]:
    """Outlier records and confirmed error rate.

    Outliers confirmed as errors indict the
    write path. Shares state whether cleaning
    or prevention is needed.
    """
    outliers = require_count(outlier_records, "outlier_records", max_count=10_000_000, min_count=0)
    total = require_sample_count(total_records, "total_records")
    confirmed = require_count(
        confirmed_errors, "confirmed_errors", max_count=10_000_000, min_count=0
    )
    share = outliers / total
    return verdict_result(
        (share >= 0.05, "outliers_five_percent_of_records"),
        (outliers > 0 and confirmed / outliers >= 0.5, "half_outliers_are_errors"),
        ok_state="outliers_contained",
        outlier_share=round(share, 4),
        confirmed_share=round(confirmed / outliers, 4) if outliers else None,
    )


def audit_coverage(
    *,
    records_audited: int,
    records_total: int,
    errors_found: int,
) -> dict[str, Any]:
    """Audit sample coverage and error rate.

    Small samples miss systematic errors.
    Coverage and error share state audit
    strength.
    """
    audited = require_population(records_audited, "records_audited")
    total = require_population(records_total, "records_total")
    errors = require_count(errors_found, "errors_found", max_count=1_000_000, min_count=0)
    coverage = audited / total
    return verdict_result(
        (coverage < 0.05, "audit_sample_too_small"),
        (errors / audited >= 0.1, "audit_error_rate_high"),
        ok_state="audit_coverage_adequate",
        coverage_share=round(coverage, 4),
        error_share=round(errors / audited, 4),
        projected_errors=round(errors / coverage),
    )


def stale_record_share(
    *,
    records_stale: int,
    records_total: int,
    stale_threshold_days: int,
) -> dict[str, Any]:
    """Records past their freshness threshold.

    Stale records mislead decisions quietly.
    Share states register decay.
    """
    stale = require_count(records_stale, "records_stale", max_count=10_000_000, min_count=0)
    total = require_sample_count(records_total, "records_total")
    threshold = require_count(stale_threshold_days, "stale_threshold_days", max_count=36_500)
    share = stale / total
    return verdict_result(
        (share >= 0.3, "third_of_records_stale"),
        (share >= 0.15, "stale_records_material"),
        ok_state="records_fresh",
        stale_share=round(share, 4),
        stale_threshold_days=threshold,
    )


def bridges_missing_ratings(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    """Bridges whose load rating has lapsed or never existed.

    A bridge without a current rating cannot legally carry
    permitted loads, and its posted limit rests on memory
    rather than analysis. This check names every open or
    restricted bridge whose latest rating predates the
    review date by more than the rating validity window,
    together with bridges that have never been rated at
    all, because both groups need engineering attention
    before the next permit decision relies on them.
    """
    day = parse_date(as_of, "as_of").isoformat()
    rows = store.fetch_all(
        """
        SELECT b.id AS bridge_id,
               b.code AS bridge_code,
               b.name AS bridge_name,
               b.status AS bridge_status,
               MAX(r.expires_on) AS latest_expiry_on,
               COUNT(r.id) AS ratings_held
        FROM bridges b
        LEFT JOIN load_ratings r ON r.bridge_id = b.id
        WHERE b.status IN ('open', 'restricted')
        GROUP BY b.id, b.code, b.name, b.status
        HAVING latest_expiry_on IS NULL
            OR latest_expiry_on < ?
        ORDER BY latest_expiry_on ASC, b.code ASC
        """,
        (day,),
    )
    for row in rows:
        row["state"] = "bridge_never_rated" if row["latest_expiry_on"] is None else "rating_lapsed"
    return rows


def elements_without_defect_history(store: Store) -> list[dict[str, Any]]:
    """Element kinds never recording a defect network-wide.

    A kind with no defect history across the whole stock
    is either genuinely durable or systematically under-
    inspected, and the register alone cannot tell which.
    Listing those kinds beside their element counts gives
    inspection planners the exact places where absence of
    evidence might be masquerading as evidence of health,
    so sampling effort can be pointed there deliberately.
    """
    rows = store.fetch_all(
        """
        SELECT e.kind AS element_kind,
               COUNT(*) AS elements,
               COUNT(DISTINCT s.bridge_id) AS bridges,
               ROUND(SUM(e.quantity), 2) AS total_quantity,
               ROUND(SUM(e.cs4), 2) AS severe_quantity
        FROM elements e
        JOIN spans s ON s.id = e.span_id
        WHERE NOT EXISTS (
            SELECT 1 FROM defects d WHERE d.element_id = e.id
        )
        GROUP BY e.kind
        ORDER BY elements DESC, e.kind ASC
        """
    )
    for row in rows:
        row["state"] = (
            "kind_severe_without_defects"
            if row["severe_quantity"]
            else "kind_without_defect_history"
        )
    return rows
