"""Network reporting: condition, backlog, and health derivations.

Aggregations run in SQL. The health index is the one derivation kept
in Python because it blends three measured signals with explicit
weights that a reader should be able to audit in one place. The
signals themselves are gathered set-based: one query returns every
bridge's element totals, open severe-defect counts, and latest
completed condition, so network views never loop per bridge.
"""

from __future__ import annotations

import json
from typing import Any

from spanmark.errors import NotFoundError
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_count,
    require_finite_range,
    require_population,
    require_share,
    rows_with_state,
    verdict_result,
)


def network_summary(store: Store, *, as_of: str) -> dict[str, Any]:
    day = parse_date(as_of, "as_of").isoformat()
    bridges = store.fetch_one(
        """
        SELECT COUNT(*) AS total,
               SUM(status = 'open') AS open_count,
               SUM(status = 'restricted') AS restricted_count,
               SUM(status = 'closed') AS closed_count,
               SUM(status = 'retired') AS retired_count,
               COALESCE(SUM(length_m), 0) AS total_length_m
        FROM bridges
        """
    )
    defects = store.fetch_one(
        """
        SELECT COUNT(*) AS open_defects,
               COALESCE(SUM(estimated_cost_cents), 0) AS backlog_cents,
               SUM(severity = 1) AS severity_1
        FROM defects WHERE status IN ('open', 'monitor', 'repair_planned')
        """
    )
    overdue = store.fetch_one(
        "SELECT COUNT(*) AS overdue_inspections FROM inspections "
        "WHERE status IN ('scheduled', 'in_progress') AND due_on < ?",
        (day,),
    )
    work = store.fetch_one(
        """
        SELECT SUM(status IN ('approved', 'scheduled', 'in_progress')) AS active_work,
               COALESCE(SUM(CASE WHEN status = 'completed'
                                 THEN actual_cents ELSE 0 END), 0) AS spent_cents
        FROM work_orders
        """
    )
    summary: dict[str, Any] = {}
    for part in (bridges, defects, overdue, work):
        if part is not None:
            summary.update({key: value or 0 for key, value in part.items()})
    return verdict_result(
        (bool(summary.get("closed_count")), "closed_bridges_present"),
        ok_state="no_closed_bridges",
        as_of=day,
        **summary,
    )


def condition_by_element_kind(store: Store) -> list[dict[str, Any]]:
    """Quantity-weighted condition-state shares per element kind."""
    return store.fetch_all(
        """
        SELECT kind,
               COUNT(*) AS elements,
               SUM(quantity) AS quantity,
               ROUND(100.0 * SUM(cs1) / SUM(quantity), 2) AS cs1_pct,
               ROUND(100.0 * SUM(cs2) / SUM(quantity), 2) AS cs2_pct,
               ROUND(100.0 * SUM(cs3) / SUM(quantity), 2) AS cs3_pct,
               ROUND(100.0 * SUM(cs4) / SUM(quantity), 2) AS cs4_pct
        FROM elements
        GROUP BY kind
        ORDER BY cs4_pct DESC, kind
        """
    )


# One row per bridge with every signal the health index blends. The
# optional id list is bound as a single JSON parameter and expanded
# with json_each, so the same statement serves one bridge, a chosen
# set, or the whole network without per-bridge queries.
_HEALTH_SIGNALS_SQL = """
WITH element_totals AS (
    SELECT s.bridge_id AS bridge_id,
           SUM(e.quantity) AS quantity,
           SUM(e.cs3) AS cs3,
           SUM(e.cs4) AS cs4
    FROM elements e JOIN spans s ON s.id = e.span_id
    GROUP BY s.bridge_id
),
defect_totals AS (
    SELECT s.bridge_id AS bridge_id,
           SUM(d.severity = 1) AS sev1,
           SUM(d.severity = 2) AS sev2
    FROM defects d
    JOIN elements e ON e.id = d.element_id
    JOIN spans s ON s.id = e.span_id
    WHERE d.status IN ('open', 'monitor', 'repair_planned')
    GROUP BY s.bridge_id
),
latest_inspection AS (
    SELECT i.bridge_id AS bridge_id, i.condition AS condition
    FROM inspections i
    WHERE i.status = 'completed'
      AND i.id = (
          SELECT i2.id FROM inspections i2
          WHERE i2.bridge_id = i.bridge_id AND i2.status = 'completed'
          ORDER BY i2.completed_on DESC, i2.id DESC LIMIT 1
      )
)
SELECT b.id AS bridge_id, b.code AS bridge_code, b.status AS status,
       COALESCE(et.quantity, 0) AS quantity,
       COALESCE(et.cs3, 0) AS cs3,
       COALESCE(et.cs4, 0) AS cs4,
       COALESCE(dt.sev1, 0) AS sev1,
       COALESCE(dt.sev2, 0) AS sev2,
       li.condition AS condition
FROM bridges b
LEFT JOIN element_totals et ON et.bridge_id = b.id
LEFT JOIN defect_totals dt ON dt.bridge_id = b.id
LEFT JOIN latest_inspection li ON li.bridge_id = b.id
WHERE (? IS NULL OR b.id IN (SELECT value FROM json_each(?)))
ORDER BY b.code
"""


def _health_from_signals(row: dict[str, Any]) -> dict[str, Any]:
    """Blend one bridge's signals into the 0..100 health index.

    Starts at 100. Element deterioration costs up to 50 points
    (quantity-weighted cs3 counts half, cs4 full), open severity-1/2
    defects cost 8/4 points each capped at 30, and the latest
    completed inspection condition below 7 costs (7 - condition) * 4.
    """
    deterioration = 0.0
    quantity = float(row["quantity"])
    if quantity > 0:
        weighted = (0.5 * float(row["cs3"]) + float(row["cs4"])) / quantity
        deterioration = round(50.0 * weighted, 2)
    sev1 = int(row["sev1"])
    sev2 = int(row["sev2"])
    defect_cost = min(30, sev1 * 8 + sev2 * 4)
    condition = int(row["condition"]) if row["condition"] is not None else None
    condition_cost = (7 - condition) * 4 if condition is not None and condition < 7 else 0
    health = max(0.0, round(100.0 - deterioration - defect_cost - condition_cost, 2))
    return verdict_result(
        (health < 50.0, "health_poor"),
        (health < 75.0, "health_fair"),
        ok_state="health_sound",
        bridge_id=int(row["bridge_id"]),
        bridge_code=row["bridge_code"],
        status=row["status"],
        health_index=health,
        deterioration_cost=deterioration,
        defect_cost=defect_cost,
        condition_cost=condition_cost,
        latest_condition=condition,
        severity_1_open=sev1,
        severity_2_open=sev2,
    )


def health_rows(store: Store, bridge_ids: list[int] | None = None) -> list[dict[str, Any]]:
    """Health for the chosen bridges (all bridges when ids is None)."""
    encoded = json.dumps(bridge_ids) if bridge_ids is not None else None
    rows = store.fetch_all(_HEALTH_SIGNALS_SQL, (encoded, encoded))
    return [_health_from_signals(row) for row in rows]


def bridge_health(store: Store, bridge_id: int) -> dict[str, Any]:
    rows = health_rows(store, [bridge_id])
    if not rows:
        raise NotFoundError(f"bridge {bridge_id} not found")
    return rows[0]


def audit_trail(
    store: Store, *, entity: str | None = None, limit: int = 100
) -> list[dict[str, Any]]:
    limit = require_count(limit, "limit", max_count=1000)
    return rows_with_state(
        store.fetch_all(
            "SELECT * FROM audit_log WHERE (? IS NULL OR entity = ?) ORDER BY id DESC LIMIT ?",
            (entity, entity, limit),
        ),
        lambda row: f"audit_{row['action']}",
    )


def health_decomposition(
    *,
    deterioration_cost: float,
    defect_cost: float,
    condition_cost: float,
) -> dict[str, Any]:
    """Which signal is dragging a bridge's health index down.

    The index blends element deterioration, open severe
    defects, and the latest inspection condition into one
    number, and one number cannot say what to do next.
    Decomposing the deduction into shares separates the
    bridge that is wearing out evenly from the bridge with
    two severe defects and sound elements: the first wants
    a renewal programme, the second wants two repairs, and
    treating either as the other wastes the budget the
    index was meant to direct. Where no signal deducts
    anything, the decomposition says the index is at its
    ceiling and further spending buys no measured health.
    """
    deterioration = require_finite_range(deterioration_cost, "deterioration_cost", 0.0, 100.0)
    defects = require_finite_range(defect_cost, "defect_cost", 0.0, 100.0)
    condition = require_finite_range(condition_cost, "condition_cost", 0.0, 100.0)
    parts = {
        "deterioration": deterioration,
        "defects": defects,
        "condition": condition,
    }
    total_deduction = sum(parts.values())
    health_index = max(0.0, 100.0 - total_deduction)
    dominant = max(parts, key=lambda name: parts[name])
    dominant_share = parts[dominant] / total_deduction if total_deduction else 0.0
    return verdict_result(
        (total_deduction == 0.0, "health_at_ceiling_no_deductions"),
        (dominant_share >= 0.6, f"health_dragged_by_{dominant}"),
        (health_index < 50.0, "health_low_from_mixed_signals"),
        ok_state="health_deductions_mixed",
        health_index=round(health_index, 2),
        total_deduction=round(total_deduction, 2),
        dominant_signal=dominant,
        dominant_share=round(dominant_share, 4),
        shares={
            name: round(points / total_deduction, 4) if total_deduction else 0.0
            for name, points in parts.items()
        },
    )


def report_freshness(
    *,
    oldest_signal_days: float,
    median_signal_days: float,
    bridges_without_recent_inspection_share: float,
    defects_unpriced_share: float,
) -> dict[str, Any]:
    """How old the evidence under a network report is.

    A network summary is a photograph whose parts were
    taken in different years: condition from the last
    inspection of each bridge, defects from whenever
    they were found, traffic from the last count. The
    headline numbers carry no date, so a report built
    on five-year-old inspections reads with the same
    confidence as one built last month. Freshness
    states the oldest and median signal ages beside
    the shares that are missing outright — bridges
    with no recent inspection at all, defects with no
    price — because a mean computed over the bridges
    that happen to have data is a statement about the
    measured subset, silently presented as the network.
    Where the median signal is older than the inspection
    cycle, the report is history, and decisions taken
    from it should be priced as such.
    """
    oldest = require_finite_range(oldest_signal_days, "oldest_signal_days", 0.0, 100_000.0)
    median = require_finite_range(median_signal_days, "median_signal_days", 0.0, 100_000.0)
    uninspected = require_finite_range(
        bridges_without_recent_inspection_share,
        "bridges_without_recent_inspection_share",
        0.0,
        1.0,
    )
    unpriced = require_share(defects_unpriced_share, "defects_unpriced_share")
    return verdict_result(
        (uninspected >= 0.25, "quarter_of_network_uninspected_recently"),
        (median > 730.0, "report_evidence_older_than_cycle"),
        (unpriced >= 0.3, "backlog_money_mostly_unpriced"),
        (oldest > 1_825.0, "oldest_signals_over_five_years"),
        ok_state="report_evidence_fresh",
        oldest_signal_years=round(oldest / 365.0, 2),
        median_signal_years=round(median / 365.0, 2),
        uninspected_share=uninspected,
        unpriced_share=unpriced,
    )


def summary_honesty(
    *,
    bridges_in_summary: int,
    bridges_in_register: int,
    excluded_retired_share: float,
    excluded_no_data_share: float,
    headline_index: float,
    index_with_excluded_estimated: float,
) -> dict[str, Any]:
    """Whether a headline summary covers what it claims.

    A network index computed over the bridges with data
    quietly drops the bridges without, and those are
    rarely the healthy ones — missing data correlates
    with neglect. Excluding retired bridges is honest
    when stated; excluding no-data bridges without
    stating it converts absence of evidence into
    evidence of health. The gap between the headline
    index and the index with excluded bridges estimated
    states the size of that conversion in points a
    reader can judge.
    """
    included = require_finite_range(
        float(bridges_in_summary), "bridges_in_summary", 0.0, 1_000_000.0
    )
    register = require_finite_range(
        float(bridges_in_register), "bridges_in_register", 1.0, 1_000_000.0
    )
    retired = require_share(excluded_retired_share, "excluded_retired_share")
    no_data = require_share(excluded_no_data_share, "excluded_no_data_share")
    headline = require_finite_range(headline_index, "headline_index", 0.0, 100.0)
    adjusted = require_finite_range(
        index_with_excluded_estimated, "index_with_excluded_estimated", 0.0, 100.0
    )
    coverage = included / register
    gap = headline - adjusted
    return verdict_result(
        (no_data >= 0.2, "fifth_of_network_missing_from_headline"),
        (gap >= 5.0, "exclusions_flatter_headline_by_five_points"),
        (coverage < 0.8, "summary_covers_minority_of_register"),
        (retired > 0 and no_data == 0, "exclusions_stated_and_honest"),
        ok_state="summary_coverage_sound",
        coverage_share=round(coverage, 4),
        headline_gap_points=round(gap, 2),
        excluded_no_data_share=no_data,
    )


def report_audience_fit(
    *,
    report_pages: int,
    median_reader_minutes: float,
    decisions_supported_last_year: int,
    reports_produced_last_year: int,
    automated_share: float,
) -> dict[str, Any]:
    """Whether reports are read and used or merely produced.

    Pages against reader minutes states whether the
    report fits its audience; decisions supported
    against reports produced states whether
    production serves choice; automation states
    whether unread reports at least cost nobody
    their weekend.
    """
    pages = require_finite_range(float(report_pages), "report_pages", 0.0, 100_000.0)
    minutes = require_finite_range(median_reader_minutes, "median_reader_minutes", 0.0, 100_000.0)
    decisions = require_finite_range(
        float(decisions_supported_last_year), "decisions_supported_last_year", 0.0, 1_000_000.0
    )
    produced = require_finite_range(
        float(reports_produced_last_year), "reports_produced_last_year", 1.0, 1_000_000.0
    )
    automated = require_share(automated_share, "automated_share")
    minutes_per_page = minutes / pages if pages else 0.0
    decisions_per_report = decisions / produced
    return verdict_result(
        (decisions == 0, "reports_support_no_decisions"),
        (pages >= 50 and minutes_per_page < 0.5, "report_longer_than_attention"),
        (decisions_per_report < 0.1, "ten_reports_per_decision"),
        (automated >= 0.8, "reporting_automated_and_used"),
        ok_state="report_audience_fit_ordinary",
        minutes_per_page=round(minutes_per_page, 2),
        decisions_per_report=round(decisions_per_report, 4),
        automated_share=automated,
    )


def condition_distribution_skew(
    *,
    good_share: float,
    fair_share: float,
    poor_share: float,
) -> dict[str, Any]:
    """Condition distribution shape across the network.

    A bimodal network hides in averages.
    Shares state whether the middle is
    hollowing out.
    """
    good = require_share(good_share, "good_share")
    fair = require_share(fair_share, "fair_share")
    poor = require_share(poor_share, "poor_share")
    total = good + fair + poor
    return verdict_result(
        (abs(total - 1.0) > 0.01, "condition_shares_do_not_sum"),
        (poor >= 0.25, "quarter_of_network_poor"),
        (fair < 0.2 and good > 0.4 and poor > 0.2, "condition_distribution_bimodal"),
        ok_state="condition_distribution_balanced",
        total_share=round(total, 4),
        weighted_condition=round(good * 9.0 + fair * 5.0 + poor * 2.0, 4),
    )


def inspection_currency(
    *,
    bridges_current: int,
    bridges_total: int,
    overdue_bridges: int,
) -> dict[str, Any]:
    """Inspection currency across the network.

    Overdue inspections mean condition data
    is stale where it matters. Currency share
    states trust in the register.
    """
    current = require_population(bridges_current, "bridges_current")
    total = require_population(bridges_total, "bridges_total")
    overdue = require_count(overdue_bridges, "overdue_bridges", max_count=1_000_000, min_count=0)
    share = current / total
    return verdict_result(
        (share < 0.8, "inspection_currency_low"),
        (overdue / total >= 0.1, "tenth_of_network_overdue"),
        ok_state="inspections_current",
        currency_share=round(share, 4),
        overdue_share=round(overdue / total, 4),
    )


def stock_trajectory_summary(
    *,
    backlog_start_cents: int,
    backlog_end_cents: int,
    spend_cents: int,
    health_start: float,
    health_end: float,
    years: float,
) -> dict[str, Any]:
    """Backlog movement and health trajectory together.

    Spending while the backlog grows signals
    deterioration outpacing repair, and slow health
    decline compounds into crisis; the summary states
    both directions in one view so a shrinking backlog
    bought by neglecting health, or the reverse, shows
    up as what it is.
    """
    backlog_start = require_count(
        backlog_start_cents, "backlog_start_cents", max_count=10**12, min_count=0
    )
    backlog_end = require_count(
        backlog_end_cents, "backlog_end_cents", max_count=10**12, min_count=0
    )
    spend = require_count(spend_cents, "spend_cents", max_count=10**12, min_count=0)
    health_from = require_finite_range(health_start, "health_start", 0.0, 100.0)
    health_to = require_finite_range(health_end, "health_end", 0.0, 100.0)
    span = require_finite_range(years, "years", 0.01, 500.0)
    change = backlog_end - backlog_start
    annual = (health_to - health_from) / span
    return verdict_result(
        (change > 0 and spend > 0, "backlog_grew_despite_spend"),
        (annual <= -2.0, "health_declining_fast"),
        (change > 0, "backlog_growing"),
        (annual < 0, "health_declining"),
        ok_state="stock_trajectory_sound",
        change_cents=change,
        implied_deterioration_cents=change + spend,
        annual_change=round(annual, 4),
        total_change=round(health_to - health_from, 4),
    )
