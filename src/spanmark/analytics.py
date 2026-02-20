"""Cross-record analytics: recurrence, estimate accuracy, trends."""

from __future__ import annotations

import math
from itertools import pairwise
from typing import Any

from spanmark.store import Store
from spanmark.validation import (
    median,
    percent_change,
    require_above,
    require_below,
    require_cents,
    require_confidence_z,
    require_count,
    require_finite_range,
    require_nonnegative,
    require_population,
    require_positive,
    require_sample_count,
    require_share,
    verdict_result,
)


def _share(part: int, total: int) -> float | None:
    """Rounded share, or None when there is nothing to share out.

    Every analytics view divides by a count that can be zero
    on an empty register; stating the empty answer once keeps
    one view from reporting 0.0 where another reports None
    for the same absence.
    """
    return round(part / total, 4) if total else None


def _grouped(rows: list[dict[str, Any]], key: str) -> dict[str, list[dict[str, Any]]]:
    """Rows bucketed by a text column, first-seen order kept.

    Latency by kind and cycle time by priority bucket the
    same way; one grouping keeps the bucket order and the
    missing-key behaviour identical across views.
    """
    buckets: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        buckets.setdefault(str(row[key]), []).append(row)
    return buckets


def defect_recurrence(store: Store) -> list[dict[str, Any]]:
    """Elements with repeated defects in the same category."""
    return store.fetch_all(
        """
        SELECT d.element_id, e.kind AS element_kind, b.code AS bridge_code,
               d.category, COUNT(*) AS occurrences,
               MIN(d.discovered_on) AS first_on,
               MAX(d.discovered_on) AS last_on
        FROM defects d
        JOIN elements e ON e.id = d.element_id
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        GROUP BY d.element_id, d.category
        HAVING COUNT(*) > 1
        ORDER BY occurrences DESC, b.code, d.category
        """
    )


def estimate_accuracy(store: Store) -> dict[str, Any]:
    """How completed work estimates compared with actual cost."""
    row = store.fetch_one(
        """
        SELECT COUNT(*) AS completed,
               COALESCE(SUM(estimated_cents), 0) AS estimated_cents,
               COALESCE(SUM(actual_cents), 0) AS actual_cents,
               SUM(actual_cents > estimated_cents) AS over_estimate,
               SUM(actual_cents < estimated_cents) AS under_estimate,
               SUM(actual_cents = estimated_cents) AS exact
        FROM work_orders WHERE status = 'completed'
        """
    )
    result: dict[str, Any] = dict(row) if row is not None else {}
    estimated = int(result.get("estimated_cents") or 0)
    actual = int(result.get("actual_cents") or 0)
    result["variance_pct"] = _variance_pct(actual, estimated)
    return result


def _variance_pct(actual: int, estimated: int) -> float | None:
    """Signed estimate variance, None when nothing was estimated."""
    return round(percent_change(actual, estimated), 2) if estimated else None


def contingency_allowance(
    *,
    base_estimate_cents: int,
    mean_variance_pct: float,
    variance_std_pct: float,
    confidence_pct: int,
    completed_orders: int,
) -> dict[str, Any]:
    """Contingency priced from the network's own estimate history.

    A flat ten percent ignores whether this owner's estimates
    run hot or cold. The allowance is the historical mean
    overrun plus a confidence-scaled spread, floored at zero
    for owners who habitually over-estimate, and it refuses
    to price from fewer than eight completed orders where
    the spread is anecdote rather than evidence.
    """
    base = require_cents(base_estimate_cents, "base_estimate_cents", allow_zero=False)
    mean = require_finite_range(mean_variance_pct, "mean_variance_pct", -90.0, 200.0)
    spread = require_finite_range(variance_std_pct, "variance_std_pct", 0.0, 200.0)
    confidence_z = require_confidence_z(confidence_pct)
    completed = require_count(
        completed_orders, "completed_orders", max_count=1_000_000, min_count=0
    )
    raw_pct = mean + confidence_z * spread
    allowance_pct = max(raw_pct, 0.0)
    return verdict_result(
        (completed < 8, "too_few_completed_orders_to_price"),
        (raw_pct <= 0.0, "estimates_run_cold_no_allowance"),
        (allowance_pct >= 25.0, "allowance_signals_estimate_problem"),
        ok_state="allowance_from_estimate_history",
        base_estimate_cents=base,
        allowance_pct=round(allowance_pct, 2),
        allowance_cents=round(base * allowance_pct / 100.0),
        budget_cents=base + round(base * allowance_pct / 100.0),
        confidence_pct=confidence_pct,
    )


def defect_queue_outlook(
    *,
    open_defects: int,
    arrivals_per_month: float,
    closures_per_month: float,
    target_open_defects: int,
) -> dict[str, Any]:
    """Months for the open-defect queue to reach a target size.

    A backlog count says where the queue stands; arrivals
    against closures say whether it is a queue at all or a
    growing liability. When closures outrun arrivals the
    months to target is plain division, and when they do
    not, the honest answer is the monthly growth the
    current crew size is signing up for.
    """
    open_count = require_count(open_defects, "open_defects", max_count=1_000_000, min_count=0)
    arrivals = require_finite_range(arrivals_per_month, "arrivals_per_month", 0.0, 100_000.0)
    closures = require_finite_range(closures_per_month, "closures_per_month", 0.0, 100_000.0)
    target = require_count(
        target_open_defects, "target_open_defects", max_count=1_000_000, min_count=0
    )
    net_per_month = arrivals - closures
    months: float | None = None
    if open_count <= target:
        months = 0.0
    elif net_per_month < 0.0:
        months = round((open_count - target) / -net_per_month, 2)
    return verdict_result(
        (open_count <= target, "already_at_or_below_target"),
        (net_per_month < 0.0, "queue_shrinking_toward_target"),
        (net_per_month == 0.0, "queue_treading_water"),
        ok_state="queue_growing_away_from_target",
        net_change_per_month=round(net_per_month, 2),
        months_to_target=months,
        open_after_twelve_months=round(max(open_count + net_per_month * 12.0, 0.0), 1),
        closure_share_of_arrivals=round(closures / arrivals, 4) if arrivals else None,
    )


def _completed_conditions(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    """Completed inspections for one bridge, oldest first.

    Trend and transition views read the same history; stating
    the completed-only filter once keeps a scheduled-but-not-
    done inspection from leaking into one view and not the
    other.
    """
    store.require_row("bridges", bridge_id)
    return store.fetch_all(
        "SELECT completed_on, kind, condition FROM inspections "
        "WHERE bridge_id = ? AND status = 'completed' "
        "ORDER BY completed_on, id",
        (bridge_id,),
    )


def condition_trend(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    """Completed inspection conditions for a bridge over time."""
    rows = _completed_conditions(store, bridge_id)
    previous: int | None = None
    for row in rows:
        condition = int(row["condition"])
        row["change"] = None if previous is None else condition - previous
        previous = condition
    return rows


def condition_transitions(store: Store, bridge_id: int) -> dict[str, Any]:
    """How often each condition grade moved to each other grade.

    A trend line shows where one bridge went; the transition
    counts show the habit behind it — whether a grade 7 here
    usually holds, slips one step, or falls off a cliff at
    the next inspection. Rows are the starting grade, and
    each row carries its own denominator so a rare grade
    with two exits is never read like a common one.
    """
    rows = _completed_conditions(store, bridge_id)
    grades = [int(row["condition"]) for row in rows]
    exits: dict[int, dict[int, int]] = {}
    for before, after in pairwise(grades):
        exits.setdefault(before, {})
        exits[before][after] = exits[before].get(after, 0) + 1
    matrix = []
    for before in sorted(exits, reverse=True):
        destinations = exits[before]
        total = sum(destinations.values())
        worsened = sum(count for grade, count in destinations.items() if grade < before)
        matrix.append(
            verdict_result(
                (destinations.get(before, 0) == total, "grade_holds"),
                ok_state="grade_moves",
                from_condition=before,
                inspections=total,
                held_share=_share(destinations.get(before, 0), total),
                worsened_share=_share(worsened, total),
                worst_drop=before - min(destinations),
                to=[
                    {"condition": grade, "count": destinations[grade]}
                    for grade in sorted(destinations, reverse=True)
                ],
            )
        )
    return verdict_result(
        (len(grades) > 1, "transitions_observed"),
        ok_state="single_inspection_no_transition",
        bridge_id=bridge_id,
        completed_inspections=len(grades),
        transitions=max(0, len(grades) - 1),
        matrix=matrix,
    )


def defect_ageing(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    """Open defects bucketed by age, counted in SQL."""
    return store.fetch_all(
        """
        SELECT CASE
                 WHEN julianday(?) - julianday(discovered_on) < 90
                     THEN 'under_90_days'
                 WHEN julianday(?) - julianday(discovered_on) < 365
                     THEN '90_to_364_days'
                 ELSE 'over_a_year'
               END AS bucket,
               COUNT(*) AS defects,
               COALESCE(SUM(estimated_cost_cents), 0) AS estimated_cents
        FROM defects
        WHERE status IN ('open', 'monitor', 'repair_planned')
        GROUP BY bucket
        ORDER BY MIN(discovered_on) DESC
        """,
        (as_of, as_of),
    )


def closure_impact(store: Store, closure_id: int) -> dict[str, Any]:
    """Closure days weighted by the bridge's latest traffic."""
    closure = store.require_row("closures", closure_id)
    row = store.fetch_one(
        """
        SELECT CAST(julianday(ends_on) - julianday(starts_on) + 1 AS INTEGER)
                   AS days,
               (SELECT vehicles_per_day FROM traffic_counts
                WHERE bridge_id = closures.bridge_id
                ORDER BY counted_on DESC, id DESC LIMIT 1) AS vehicles_per_day
        FROM closures WHERE id = ?
        """,
        (closure_id,),
    )
    days = int(row["days"]) if row is not None else 0
    vehicles = row["vehicles_per_day"] if row is not None else None
    return verdict_result(
        (vehicles is not None, "closure_impact_weighted"),
        ok_state="closure_without_traffic_count",
        closure_id=closure_id,
        bridge_id=closure["bridge_id"],
        kind=closure["kind"],
        days=days,
        vehicles_per_day=vehicles,
        vehicle_days_affected=days * int(vehicles) if vehicles is not None else None,
    )


def inspection_latency(store: Store) -> dict[str, Any]:
    """How late completed inspections ran against their due dates.

    A programme that completes every inspection a month late is
    a different programme from the one on paper. Latency is
    measured from due date, not scheduled date, because the
    due date is the promise the network plan made.
    """
    rows = store.fetch_all(
        """
        SELECT kind,
               CAST(julianday(completed_on) - julianday(due_on) AS INTEGER)
                   AS late_days
        FROM inspections
        WHERE status = 'completed' AND completed_on IS NOT NULL
        ORDER BY kind, late_days
        """
    )
    kinds = []
    for kind, kind_rows in sorted(_grouped(rows, "kind").items()):
        values = sorted(int(row["late_days"]) for row in kind_rows)
        kinds.append(
            verdict_result(
                (median(values) <= 0, "kind_mostly_on_time"),
                ok_state="kind_runs_late",
                kind=kind,
                completed=len(values),
                on_time=sum(1 for value in values if value <= 0),
                median_late_days=round(median(values), 1),
                worst_late_days=values[-1],
                mean_late_days=round(sum(values) / len(values), 1),
            )
        )
    on_time = sum(1 for row in rows if int(row["late_days"]) <= 0)
    on_time_share = _share(on_time, len(rows))
    return verdict_result(
        (on_time_share is not None and on_time_share >= 0.8, "inspections_mostly_on_time"),
        ok_state="inspection_latency_material",
        completed=len(rows),
        on_time_share=on_time_share,
        by_kind=kinds,
    )


def defect_severity_mix(store: Store) -> dict[str, Any]:
    """Open defects by severity, with the money attached.

    Severity counts alone mislead: a hundred cosmetic defects
    matter less than three structural ones. The mix carries
    estimated cost beside each band so the tail is visible in
    both units.
    """
    rows = store.fetch_all(
        """
        SELECT severity,
               COUNT(*) AS defects,
               COALESCE(SUM(estimated_cost_cents), 0) AS estimated_cents,
               MIN(discovered_on) AS oldest_on
        FROM defects
        WHERE status IN ('open', 'monitor', 'repair_planned')
        GROUP BY severity
        ORDER BY severity DESC
        """
    )
    total_defects = sum(int(row["defects"]) for row in rows)
    total_cents = sum(int(row["estimated_cents"]) for row in rows)
    bands = [
        verdict_result(
            (int(row["severity"]) >= 4, "severe_band"),
            ok_state="lower_band",
            severity=int(row["severity"]),
            defects=int(row["defects"]),
            share=_share(int(row["defects"]), total_defects) or 0.0,
            estimated_cents=int(row["estimated_cents"]),
            oldest_on=row["oldest_on"],
        )
        for row in rows
    ]
    severe = sum(int(row["defects"]) for row in rows if int(row["severity"]) >= 4)
    return verdict_result(
        (bool(total_defects), "open_defects_present"),
        ok_state="no_open_defects",
        open_defects=total_defects,
        estimated_cents=total_cents,
        severe_share=_share(severe, total_defects),
        bands=bands,
    )


def work_order_cycle_time(store: Store) -> dict[str, Any]:
    """Planned span against actual span for completed work.

    Estimates price the work; cycle time prices the disruption.
    A contractor whose jobs overrun their planned window by
    half again is closing lanes longer than the public was
    told, whatever the invoice says.
    """
    rows = store.fetch_all(
        """
        SELECT priority,
               CAST(julianday(planned_end) - julianday(planned_start) + 1
                    AS INTEGER) AS planned_days,
               CAST(julianday(completed_on) - julianday(planned_start) + 1
                    AS INTEGER) AS actual_days
        FROM work_orders
        WHERE status = 'completed'
          AND planned_start IS NOT NULL
          AND planned_end IS NOT NULL
          AND completed_on IS NOT NULL
        ORDER BY priority, planned_days
        """
    )
    priorities = []
    for priority, priority_rows in sorted(_grouped(rows, "priority").items()):
        pairs = [(int(row["planned_days"]), int(row["actual_days"])) for row in priority_rows]
        planned = sum(pair[0] for pair in pairs)
        actual = sum(pair[1] for pair in pairs)
        priorities.append(
            verdict_result(
                (actual > planned, "priority_overruns_window"),
                ok_state="priority_within_window",
                priority=priority,
                completed=len(pairs),
                planned_days=planned,
                actual_days=actual,
                overrun_share=_share(actual - planned, planned),
                finished_early=sum(1 for pair in pairs if pair[1] < pair[0]),
            )
        )
    return verdict_result(
        (bool(rows), "cycle_time_measured"),
        ok_state="no_completed_work_to_measure",
        completed=len(rows),
        by_priority=priorities,
    )


def detection_sample_size(
    *,
    defect_prevalence_share: float,
    confidence_share: float,
    elements_available: int,
) -> dict[str, Any]:
    """Elements to inspect to be confident of finding a defect.

    Inspecting a sample and finding nothing proves little
    unless the sample was sized for the prevalence worth
    catching. If five percent of elements carry the defect,
    each clean element multiplies the chance of having
    missed them all by 0.95; the sample that drives that
    product under five percent is the smallest inspection
    whose clean result means anything. When the required
    sample exceeds the elements that exist, the honest
    answer is a census, and the achieved confidence of
    inspecting everything is reported instead of a sample
    size nobody can take.
    """
    prevalence = require_finite_range(
        defect_prevalence_share, "defect_prevalence_share", 0.0001, 1.0
    )
    confidence = require_finite_range(confidence_share, "confidence_share", 0.5, 0.999)
    available = require_count(elements_available, "elements_available", max_count=10_000_000)
    if prevalence >= 1.0:
        required = 1
    else:
        required = math.ceil(math.log(1.0 - confidence) / math.log(1.0 - prevalence))
    inspected = min(required, available)
    achieved = 1.0 - (1.0 - prevalence) ** inspected
    return verdict_result(
        (required > available, "census_required_sample_exceeds_population"),
        (required >= available * 0.8, "sample_nearly_a_census"),
        ok_state="sample_sized_for_prevalence",
        required_sample=required,
        elements_available=available,
        inspected_share=round(inspected / available, 4),
        achieved_confidence_share=round(achieved, 4),
        miss_probability_share=round(1.0 - achieved, 4),
    )


def latency_profile(
    *,
    median_days: float,
    p90_days: float,
    target_days: float,
    share_over_target: float,
    oldest_open_days: float,
) -> dict[str, Any]:
    """Judge a queue by its tail, not its median.

    Median latency flatters every queue: half the work
    is always faster than it, however bad the rest gets.
    The ninetieth percentile and the oldest open item
    are where neglect lives, because the items that wait
    longest are usually the ones nobody wants — the
    awkward defect, the disputed invoice, the bridge
    with no owner. A queue whose median meets target
    while its tail runs multiples past it is not meeting
    target; it is meeting the easy half of target.
    """
    median = require_finite_range(median_days, "median_days", 0.0, 10_000.0)
    p90 = require_finite_range(p90_days, "p90_days", 0.0, 10_000.0)
    target = require_positive(target_days, "target_days", max_value=10_000.0)
    over = require_finite_range(share_over_target, "share_over_target", 0.0, 1.0)
    oldest = require_finite_range(oldest_open_days, "oldest_open_days", 0.0, 100_000.0)
    tail_ratio = p90 / median if median > 0 else 0.0
    return verdict_result(
        (oldest >= target * 10.0, "oldest_item_abandoned"),
        (median <= target and p90 >= target * 3.0, "median_flatters_a_long_tail"),
        (over >= 0.5, "majority_over_target"),
        (p90 <= target, "latency_within_target"),
        ok_state="latency_tail_over_target",
        median_days=median,
        p90_days=p90,
        tail_to_median_ratio=round(tail_ratio, 4),
        share_over_target=over,
        oldest_open_days=oldest,
    )


def recurrence_watch_interval(
    *,
    observed_events: int,
    exposure_years: float,
    prior_rate_per_year: float,
    prior_strength_years: float,
    target_probability_share: float,
    horizon_years: float,
) -> dict[str, Any]:
    """Set a watch interval from a Gamma-Poisson recurrence rate.

    A defect seen three times in ten years is not a rate
    known to three decimal places. The prior carries what
    comparable bridges taught before this one spoke, its
    strength says how many exposure years that lesson is
    worth, and the posterior keeps a short quiet record
    from being read as immunity. The predictive chance
    uses the whole posterior rather than its mean, so
    uncertainty itself shortens the interval when the
    evidence is thin.
    """
    events = require_count(observed_events, "observed_events", max_count=1_000_000, min_count=0)
    exposure = require_positive(exposure_years, "exposure_years", max_value=10_000.0)
    prior_rate = require_finite_range(prior_rate_per_year, "prior_rate_per_year", 0.0, 1_000.0)
    prior_strength = require_positive(
        prior_strength_years, "prior_strength_years", max_value=10_000.0
    )
    target = require_finite_range(
        target_probability_share, "target_probability_share", 0.0001, 0.9999
    )
    horizon = require_positive(horizon_years, "horizon_years", max_value=1_000.0)
    alpha = prior_rate * prior_strength + events
    beta = prior_strength + exposure
    if alpha <= 0.0:
        return verdict_result(
            (True, "no_prior_or_observed_recurrence_evidence"),
            posterior_rate_per_year=0.0,
            probability_within_horizon_share=0.0,
            watch_interval_years=None,
        )
    posterior_rate = alpha / beta
    no_event_share = (beta / (beta + horizon)) ** alpha
    probability = 1.0 - no_event_share
    watch_interval = beta * ((1.0 - target) ** (-1.0 / alpha) - 1.0)
    evidence_share = exposure / beta
    return verdict_result(
        (probability >= 0.5, "recurrence_more_likely_than_not_in_horizon"),
        (prior_rate > 0.0 and posterior_rate >= prior_rate * 2.0, "rate_double_the_prior"),
        (watch_interval < 0.25, "watch_interval_under_a_quarter_year"),
        (evidence_share < 0.25, "prior_still_dominates_the_evidence"),
        ok_state="watch_interval_from_recurrence_evidence",
        posterior_rate_per_year=round(posterior_rate, 4),
        probability_within_horizon_share=round(probability, 4),
        watch_interval_years=round(watch_interval, 4),
        evidence_share=round(evidence_share, 4),
        posterior_events=round(alpha, 4),
        posterior_exposure_years=round(beta, 4),
    )


def estimate_bias_correction(
    *,
    estimates_count: int,
    mean_actual_to_estimate_ratio: float,
    ratio_std: float,
    proposed_estimate_cents: int,
    contingency_share: float,
) -> dict[str, Any]:
    """Correct a new estimate by the house track record.

    Estimates that historically land twenty percent
    under actuals will do so again unless corrected.
    The mean ratio reprices the proposal; the ratio
    spread prices the contingency honestly, because a
    flat ten percent against a known bias is not
    prudence but arithmetic denial.
    """
    count = require_count(estimates_count, "estimates_count", max_count=10_000_000)
    mean_ratio = require_finite_range(
        mean_actual_to_estimate_ratio, "mean_actual_to_estimate_ratio", 0.0, 100.0
    )
    std = require_finite_range(ratio_std, "ratio_std", 0.0, 100.0)
    proposed = require_cents(proposed_estimate_cents, "proposed_estimate_cents")
    contingency = require_share(contingency_share, "contingency_share")
    corrected = proposed * mean_ratio
    upper = proposed * (mean_ratio + 1.645 * std)
    budget = proposed * (1.0 + contingency)
    return verdict_result(
        (count < 10, "too_few_estimates_to_correct_from"),
        (mean_ratio >= 1.25, "estimates_systematically_a_quarter_light"),
        (budget < corrected, "contingency_does_not_cover_known_bias"),
        (budget < upper, "contingency_below_upper_outcome"),
        ok_state="estimate_corrected_and_contingency_holds",
        corrected_estimate_cents=round(corrected),
        upper_outcome_cents=round(upper),
        budget_with_contingency_cents=round(budget),
        shortfall_against_corrected_cents=round(max(corrected - budget, 0.0)),
    )


def defect_concentration(
    *,
    herfindahl_share: float,
    largest_bridge_share: float,
    bridges_with_defects: int,
    total_defects: int,
) -> dict[str, Any]:
    """Whether defects are a fleet problem or a few bridges.

    The Herfindahl sum of squared shares converts to an
    effective bridge count: defects spread evenly over
    twenty bridges behave like twenty, defects piled on
    four behave like four however long the register is.
    Concentration decides whether money goes to a
    programme or to named structures.
    """
    herfindahl = require_share(herfindahl_share, "herfindahl_share")
    largest = require_share(largest_bridge_share, "largest_bridge_share")
    bridges = require_count(bridges_with_defects, "bridges_with_defects", max_count=10_000_000)
    defects = require_count(total_defects, "total_defects", max_count=10_000_000)
    effective = 1.0 / herfindahl if herfindahl else float(bridges)
    even_share = 1.0 / bridges
    return verdict_result(
        (largest >= 0.5, "one_bridge_holds_half_the_defects"),
        (effective <= bridges / 4.0, "defects_concentrated_on_few_bridges"),
        (herfindahl <= even_share * 1.5, "defects_spread_evenly_fleet_wide"),
        ok_state="defect_concentration_moderate",
        effective_bridge_count=round(effective, 2),
        even_share=round(even_share, 4),
        defects_per_bridge=round(defects / bridges, 2),
        largest_bridge_defects=round(largest * defects, 2),
    )


def survival_estimate(
    *,
    at_risk_start: int,
    failures: int,
    censored: int,
    interval_years: float,
) -> dict[str, Any]:
    """Survival over one interval with censoring stated.

    Components still in service at the interval end are
    censored, not immortal: Kaplan-Meier survival counts
    failures against those at risk, and Greenwood's
    variance states how thin the evidence is. Treating
    censored units as survivors forever flatters every
    cohort that was merely young.
    """
    at_risk = require_count(at_risk_start, "at_risk_start", max_count=10_000_000)
    failed = require_count(failures, "failures", max_count=10_000_000, min_count=0)
    censored_count = require_count(censored, "censored", max_count=10_000_000, min_count=0)
    interval = require_positive(interval_years, "interval_years", max_value=500.0)
    require_below(
        failed + censored_count,
        "failures plus censored",
        at_risk,
        "at_risk_start",
        allow_equal=True,
    )
    survival = 1.0 - failed / at_risk
    if failed and at_risk > failed:
        variance = survival**2 * failed / (at_risk * (at_risk - failed))
    else:
        variance = 0.0
    std = math.sqrt(variance)
    hazard = failed / (at_risk * interval)
    return verdict_result(
        (at_risk < 30, "too_few_at_risk_for_survival_estimate"),
        (survival < 0.8, "survival_below_eighty_percent_in_interval"),
        (censored_count > at_risk / 2, "most_of_cohort_censored_evidence_thin"),
        ok_state="survival_estimate_workable",
        survival_share=round(survival, 4),
        greenwood_std=round(std, 4),
        annual_hazard_share=round(hazard, 4),
        still_at_risk=at_risk - failed - censored_count,
    )


def regression_to_mean_check(
    *,
    selected_mean_index: float,
    population_mean_index: float,
    reliability_share: float,
    threshold_index: float,
) -> dict[str, Any]:
    """How much improvement is just regression to the mean.

    Bridges selected for being worst will look better at
    re-inspection even if nothing was done, because part
    of their score was noise. Reliability states the
    share that persists; the expected retest mean keeps
    treatment claims honest against that baseline.
    """
    selected = require_finite_range(selected_mean_index, "selected_mean_index", 0.0, 100.0)
    population = require_finite_range(population_mean_index, "population_mean_index", 0.0, 100.0)
    reliability = require_share(reliability_share, "reliability_share")
    threshold = require_finite_range(threshold_index, "threshold_index", 0.0, 100.0)
    expected = population + reliability * (selected - population)
    free_gain = expected - selected
    return verdict_result(
        (reliability < 0.5, "selection_mostly_noise_expect_large_rebound"),
        (expected >= threshold and selected < threshold, "crosses_threshold_on_noise_alone"),
        (free_gain >= 5.0, "five_points_of_free_improvement_expected"),
        ok_state="regression_effect_small",
        expected_retest_index=round(expected, 4),
        free_gain_points=round(free_gain, 4),
        persistent_gap_points=round(population - expected, 4),
    )


def false_discovery_estimate(
    *,
    tests_run: int,
    significant_results: int,
    alpha_share: float,
    true_effect_share: float,
) -> dict[str, Any]:
    """Share of significant findings expected to be false.

    Screening a hundred defect patterns at five percent
    significance manufactures false alarms by arithmetic.
    Expected false positives against significant results
    states the false discovery share, so a finding list
    can be read with its contamination priced in.
    """
    tests = require_count(tests_run, "tests_run", max_count=10_000_000)
    significant = require_count(
        significant_results, "significant_results", max_count=10_000_000, min_count=0
    )
    alpha = require_share(alpha_share, "alpha_share")
    true_share = require_share(true_effect_share, "true_effect_share")
    require_below(significant, "significant_results", tests, "tests_run", allow_equal=True)
    expected_false = tests * (1.0 - true_share) * alpha
    fdr = expected_false / significant if significant else 0.0
    return verdict_result(
        (significant == 0, "no_significant_results_to_judge"),
        (fdr >= 0.5, "half_the_findings_expected_false"),
        (fdr >= 0.2, "false_discovery_share_material"),
        ok_state="false_discovery_share_low",
        expected_false_positives=round(expected_false, 2),
        false_discovery_share=round(min(fdr, 1.0), 4),
        expected_true_positives=round(max(significant - expected_false, 0.0), 2),
    )


def inter_rater_agreement(
    *,
    observed_agreement_share: float,
    chance_agreement_share: float,
    ratings: int,
) -> dict[str, Any]:
    """Inspector agreement beyond chance, as kappa.

    Two inspectors agreeing eighty-five percent sounds
    strong until chance agreement on mostly-sound
    elements is priced in. Kappa states the agreement
    that remains, and ratings count states whether it
    is measured or guessed.
    """
    observed = require_share(observed_agreement_share, "observed_agreement_share")
    chance = require_share(chance_agreement_share, "chance_agreement_share")
    count = require_count(ratings, "ratings", max_count=10_000_000)
    require_below(chance, "chance_agreement_share", 1.0, "one")
    kappa = (observed - chance) / (1.0 - chance)
    std_error = math.sqrt(observed * (1.0 - observed) / count) / (1.0 - chance)
    return verdict_result(
        (count < 30, "too_few_ratings_to_judge_agreement"),
        (kappa < 0.4, "inspector_agreement_weak_beyond_chance"),
        (kappa < 0.6, "inspector_agreement_moderate"),
        (kappa >= 0.8, "inspector_agreement_strong"),
        ok_state="inspector_agreement_substantial",
        kappa=round(kappa, 4),
        kappa_std_error=round(std_error, 4),
        disagreement_share=round(1.0 - observed, 4),
    )


def effect_size_estimate(
    *,
    mean_before: float,
    mean_after: float,
    pooled_std: float,
    samples_each: int,
) -> dict[str, Any]:
    """Standardised effect of an intervention, with spread.

    Raw condition-point gains cannot be compared across
    measures with different scatter. Cohen's d states
    the shift in standard deviations, and its standard
    error states whether the shift is measured or
    merely hoped.
    """
    before = require_finite_range(mean_before, "mean_before", -1e9, 1e9)
    after = require_finite_range(mean_after, "mean_after", -1e9, 1e9)
    std = require_positive(pooled_std, "pooled_std", max_value=1e9)
    samples = require_count(samples_each, "samples_each", max_count=10_000_000)
    effect = (after - before) / std
    std_error = math.sqrt(2.0 / samples + effect**2 / (4.0 * samples))
    return verdict_result(
        (samples < 20, "too_few_samples_to_judge_effect"),
        (abs(effect) < 0.2, "effect_small_in_standard_deviations"),
        (abs(effect) >= 0.8, "effect_large_in_standard_deviations"),
        (abs(effect) >= 0.5, "effect_medium_in_standard_deviations"),
        ok_state="effect_small_to_medium",
        cohens_d=round(effect, 4),
        effect_std_error=round(std_error, 4),
        raw_shift=round(after - before, 4),
    )


def multiple_comparison_threshold(
    *,
    tests_run: int,
    family_alpha_share: float,
) -> dict[str, Any]:
    """Per-test significance that keeps family error honest.

    Twenty pattern tests at five percent each give a
    sixty-four percent chance of one false alarm.
    Bonferroni and Sidak thresholds state the per-test
    bar that keeps the family rate where it was
    promised.
    """
    tests = require_count(tests_run, "tests_run", max_count=10_000_000)
    alpha = require_share(family_alpha_share, "family_alpha_share")
    bonferroni = alpha / tests
    sidak = 1.0 - (1.0 - alpha) ** (1.0 / tests)
    family_error = 1.0 - (1.0 - alpha) ** tests
    return verdict_result(
        (tests == 1, "single_test_no_correction_needed"),
        (family_error >= 0.5, "uncorrected_family_error_over_half"),
        (tests >= 20, "correction_material_at_this_test_count"),
        ok_state="correction_modest",
        bonferroni_alpha_share=round(bonferroni, 6),
        sidak_alpha_share=round(sidak, 6),
        uncorrected_family_error_share=round(family_error, 4),
    )


def odds_ratio_estimate(
    *,
    exposed_cases: int,
    exposed_total: int,
    unexposed_cases: int,
    unexposed_total: int,
) -> dict[str, Any]:
    """Odds of defect with an exposure against without.

    Deicing salt, heavy axle routes, marine spray:
    exposures are blamed by anecdote until the odds
    ratio states how much likelier defects are where
    the exposure is present, with its spread.
    """
    cases_e = require_count(exposed_cases, "exposed_cases", max_count=10_000_000, min_count=0)
    total_e = require_count(exposed_total, "exposed_total", max_count=10_000_000)
    cases_u = require_count(unexposed_cases, "unexposed_cases", max_count=10_000_000, min_count=0)
    total_u = require_count(unexposed_total, "unexposed_total", max_count=10_000_000)
    require_below(cases_e, "exposed_cases", total_e, "exposed_total", allow_equal=True)
    require_below(cases_u, "unexposed_cases", total_u, "unexposed_total", allow_equal=True)
    cells = (cases_e, total_e - cases_e, cases_u, total_u - cases_u)
    if min(cells) == 0:
        return verdict_result(
            ok_state="odds_ratio_undefined_with_empty_cell",
            odds_ratio=None,
            exposed_risk_share=round(cases_e / total_e, 4),
            unexposed_risk_share=round(cases_u / total_u, 4),
        )
    odds = (cases_e / (total_e - cases_e)) / (cases_u / (total_u - cases_u))
    std_error = math.sqrt(sum(1.0 / cell for cell in cells))
    return verdict_result(
        (min(cells) < 5, "cells_too_small_for_stable_odds"),
        (odds >= 3.0, "exposure_triples_defect_odds"),
        (odds >= 1.5, "exposure_raises_defect_odds"),
        (odds <= 0.67, "exposure_lowers_defect_odds"),
        ok_state="exposure_odds_near_neutral",
        odds_ratio=round(odds, 4),
        log_odds_std_error=round(std_error, 4),
        exposed_risk_share=round(cases_e / total_e, 4),
        unexposed_risk_share=round(cases_u / total_u, 4),
    )


def attributable_fraction(
    *,
    risk_exposed_share: float,
    risk_unexposed_share: float,
    exposure_prevalence_share: float,
) -> dict[str, Any]:
    """Share of defects the exposure accounts for.

    A strong odds ratio on a rare exposure explains
    few defects; a modest one on a common exposure
    explains many. Attributable fractions among the
    exposed and in the population state where removing
    the exposure would actually bite.
    """
    exposed = require_positive(risk_exposed_share, "risk_exposed_share", max_value=1.0)
    unexposed = require_share(risk_unexposed_share, "risk_unexposed_share")
    prevalence = require_share(exposure_prevalence_share, "exposure_prevalence_share")
    relative_risk = exposed / unexposed if unexposed else None
    among_exposed = (exposed - unexposed) / exposed
    population_risk = prevalence * exposed + (1.0 - prevalence) * unexposed
    population = (population_risk - unexposed) / population_risk if population_risk else 0.0
    return verdict_result(
        (among_exposed <= 0, "exposure_not_raising_risk"),
        (population >= 0.5, "exposure_accounts_for_half_of_defects"),
        (among_exposed >= 0.5, "half_of_exposed_defects_attributable"),
        ok_state="attributable_share_modest",
        relative_risk=round(relative_risk, 4) if relative_risk is not None else None,
        attributable_among_exposed_share=round(among_exposed, 4),
        attributable_population_share=round(population, 4),
    )


def market_concentration(
    *,
    largest_share: float,
    top_four_share: float,
    participants: int,
) -> dict[str, Any]:
    """How concentrated supply or defect ownership is.

    One contractor holding most of the programme is a
    resilience fact, not a procurement detail. Largest
    and top-four shares against participant count state
    whether alternatives genuinely exist.
    """
    largest = require_share(largest_share, "largest_share")
    top_four = require_share(top_four_share, "top_four_share")
    count = require_count(participants, "participants", max_count=10_000_000)
    require_below(largest, "largest_share", top_four, "top_four_share", allow_equal=True)
    return verdict_result(
        (largest >= 0.5, "single_participant_holds_half"),
        (top_four >= 0.8, "top_four_dominate"),
        (count < 4, "fewer_than_four_participants"),
        (top_four < 0.4, "supply_well_spread"),
        ok_state="concentration_moderate",
        largest_share=round(largest, 4),
        rest_share=round(1.0 - top_four, 4),
        effective_participants=round(1.0 / max(largest, 1e-9), 2),
    )


def percentile_rank(
    *,
    value: float,
    mean_value: float,
    std_value: float,
) -> dict[str, Any]:
    """Where one bridge sits in the fleet distribution.

    Raw condition scores invite league tables without
    spread. Z score and percentile state whether a
    bridge is ordinary, tail, or outlier worth its own
    investigation.
    """
    observed = require_finite_range(value, "value", -1e12, 1e12)
    mean = require_finite_range(mean_value, "mean_value", -1e12, 1e12)
    std = require_positive(std_value, "std_value", max_value=1e12)
    z = (observed - mean) / std
    percentile = 50.0 * (1.0 + math.erf(z / math.sqrt(2.0)))
    return verdict_result(
        (abs(z) >= 3.0, "outlier_beyond_three_sigma"),
        (abs(z) >= 2.0, "tail_of_distribution"),
        (abs(z) < 0.5, "near_fleet_average"),
        ok_state="within_normal_spread",
        z_score=round(z, 3),
        percentile=round(percentile, 2),
    )


def sampling_precision(
    *,
    proportion: float,
    sample_size: int,
) -> dict[str, Any]:
    """Margin around a sampled defect proportion.

    Inspecting a sample and quoting its rate as the
    network rate hides sampling noise. Standard error
    and the 95% margin state how far the true rate
    plausibly sits from the sampled one.
    """
    rate = require_share(proportion, "proportion")
    size = require_count(sample_size, "sample_size", max_count=10_000_000)
    standard_error = math.sqrt(rate * (1.0 - rate) / size)
    margin = 1.96 * standard_error
    return verdict_result(
        (margin >= 0.1, "sample_too_small_for_decision"),
        (margin >= 0.05, "sample_margin_wide"),
        ok_state="sample_precision_adequate",
        standard_error=round(standard_error, 4),
        margin_95=round(margin, 4),
        lower_bound=round(max(rate - margin, 0.0), 4),
        upper_bound=round(min(rate + margin, 1.0), 4),
    )


def multiple_comparisons(
    *,
    tests_run: int,
    alpha: float,
) -> dict[str, Any]:
    """False alarms expected from testing many bridges.

    Screening hundreds of elements at five percent
    significance manufactures false positives by
    arithmetic. Familywise error and the Bonferroni
    level state the correction the screen needs.
    """
    tests = require_population(tests_run, "tests_run")
    level = require_share(alpha, "alpha")
    familywise = 1.0 - (1.0 - level) ** tests
    return verdict_result(
        (familywise >= 0.9, "false_alarm_near_certain_uncorrected"),
        (familywise >= 0.5, "false_alarm_more_likely_than_not"),
        ok_state="familywise_error_contained",
        familywise_error_share=round(familywise, 4),
        expected_false_positives=round(tests * level, 4),
        bonferroni_alpha=round(level / tests, 6),
    )


def winsorised_mean_check(
    *,
    raw_mean: float,
    winsorised_mean: float,
    sample_std: float,
) -> dict[str, Any]:
    """Outlier pull on a mean, in standard deviations.

    A raw mean far from its winsorised twin is
    being dragged by extremes. The gap in noise
    units states whether reporting the raw mean
    misleads more than it informs.
    """
    raw = require_finite_range(raw_mean, "raw_mean", -1e9, 1e9)
    winsorised = require_finite_range(winsorised_mean, "winsorised_mean", -1e9, 1e9)
    std = require_positive(sample_std, "sample_std", max_value=1e9)
    pull = abs(raw - winsorised) / std
    return verdict_result(
        (pull >= 0.5, "outliers_drag_mean_heavily"),
        (pull >= 0.2, "outlier_pull_material"),
        ok_state="mean_robust_to_outliers",
        pull_in_std=round(pull, 4),
        raw_gap=round(raw - winsorised, 4),
    )


def missingness_bias(
    *,
    missing_share: float,
    observed_rate: float,
    missing_rate_assumed: float,
) -> dict[str, Any]:
    """True rate bounds under non-random missingness.

    Missing inspections are rarely missing at
    random. Blending the observed rate with an
    assumed rate for the missing states how far
    the headline could move.
    """
    missing = require_share(missing_share, "missing_share")
    observed = require_share(observed_rate, "observed_rate")
    assumed = require_share(missing_rate_assumed, "missing_rate_assumed")
    blended = (1.0 - missing) * observed + missing * assumed
    return verdict_result(
        (missing >= 0.3, "third_of_data_missing"),
        (abs(blended - observed) >= 0.05, "headline_moves_five_points"),
        ok_state="missingness_bias_small",
        blended_rate=round(blended, 4),
        headline_gap=round(blended - observed, 4),
    )


def calibration_slope(
    *,
    predicted_spread: float,
    observed_spread: float,
) -> dict[str, Any]:
    """Observed against predicted spread of outcomes.

    Forecasts whose predicted spread exceeds the
    observed are overconfident in reverse: too
    timid. Slope near one states the uncertainty
    claims match reality.
    """
    predicted = require_positive(predicted_spread, "predicted_spread", max_value=1e12)
    observed = require_nonnegative(observed_spread, "observed_spread", max_value=1e12)
    slope = observed / predicted
    return verdict_result(
        (slope >= 1.5, "outcomes_wider_than_predicted"),
        (slope <= 0.67, "outcomes_narrower_than_predicted"),
        ok_state="spread_calibrated",
        calibration_slope=round(slope, 4),
    )


def base_rate_neglect(
    *,
    test_sensitivity_share: float,
    false_positive_share: float,
    prevalence_share: float,
) -> dict[str, Any]:
    """Posterior probability a flagged defect is real.

    Accurate tests on rare defects mostly flag
    false alarms. Bayes with the prevalence
    states the share of flags worth a crew visit.
    """
    sensitivity = require_share(test_sensitivity_share, "test_sensitivity_share")
    false_positive = require_share(false_positive_share, "false_positive_share")
    prevalence = require_share(prevalence_share, "prevalence_share")
    true_flags = sensitivity * prevalence
    false_flags = false_positive * (1.0 - prevalence)
    total = true_flags + false_flags
    require_above(total, "flag rate", 0.0, "zero")
    posterior = true_flags / total
    return verdict_result(
        (posterior < 0.5, "most_flags_false_alarms"),
        (posterior >= 0.9, "flags_nearly_always_real"),
        ok_state="flags_mostly_real",
        posterior_share=round(posterior, 4),
        false_alarm_share=round(1.0 - posterior, 4),
    )


def interquartile_check(
    *,
    first_quartile: float,
    median_value: float,
    third_quartile: float,
) -> dict[str, Any]:
    """Quartile ordering and skew of a distribution.

    Median position inside the interquartile
    range states skew without assuming a shape.
    Crossed quartiles betray broken aggregation.
    """
    first = require_finite_range(first_quartile, "first_quartile", -1e12, 1e12)
    middle = require_finite_range(median_value, "median_value", -1e12, 1e12)
    third = require_finite_range(third_quartile, "third_quartile", -1e12, 1e12)
    crossed = not (first <= middle <= third)
    width = third - first
    position = (middle - first) / width if width > 0 else None
    return verdict_result(
        (crossed, "quartiles_crossed"),
        (position is not None and position <= 0.25, "median_low_in_range_right_skew"),
        (position is not None and position >= 0.75, "median_high_in_range_left_skew"),
        ok_state="distribution_near_symmetric",
        interquartile_range=round(width, 4),
        median_position=round(position, 4) if position is not None else None,
    )


def entropy_check(
    *,
    categories: int,
    largest_share: float,
) -> dict[str, Any]:
    """Category concentration against uniform spread.

    Largest share against the uniform benchmark
    states whether a classification carries
    information or merely labels.
    """
    count = require_population(categories, "categories")
    largest = require_share(largest_share, "largest_share")
    uniform = 1.0 / count
    require_below(uniform, "uniform share", largest, "largest_share", allow_equal=True)
    return verdict_result(
        (largest >= 0.8, "one_category_dominates"),
        (largest >= uniform * 3, "concentration_triple_uniform"),
        ok_state="categories_spread",
        uniform_share=round(uniform, 4),
        concentration_multiple=round(largest / uniform, 4),
    )


def coefficient_of_variation(
    *,
    mean_value: float,
    std_value: float,
) -> dict[str, Any]:
    """Spread relative to the mean.

    Absolute spread misleads across scales;
    coefficient of variation states whether
    variability is large for the quantity.
    """
    mean = require_positive(mean_value, "mean_value", max_value=1e12)
    std = require_nonnegative(std_value, "std_value", max_value=1e12)
    coefficient = std / mean
    return verdict_result(
        (coefficient >= 1.0, "spread_exceeds_mean"),
        (coefficient >= 0.5, "relative_spread_high"),
        ok_state="relative_spread_moderate",
        coefficient=round(coefficient, 4),
    )


def trimmed_share_check(
    *,
    observations: int,
    trimmed: int,
    trim_share_each_tail: float,
) -> dict[str, Any]:
    """Trimmed observations against the stated trim.

    Trimming more than declared quietly edits
    the evidence. Actual against declared
    states whether the trim was honest.
    """
    count = require_sample_count(observations, "observations")
    removed = require_count(trimmed, "trimmed", max_count=10_000_000, min_count=0)
    require_below(removed, "trimmed", count, "observations", allow_equal=True)
    declared = require_share(trim_share_each_tail, "trim_share_each_tail")
    actual = removed / count
    expected = declared * 2.0
    return verdict_result(
        (actual > expected * 1.5 and expected > 0, "trimmed_far_more_than_declared"),
        (actual > expected and expected > 0, "trimmed_more_than_declared"),
        ok_state="trim_as_declared",
        actual_trim_share=round(actual, 4),
        expected_trim_share=round(expected, 4),
    )


def gini_concentration(
    *,
    gini_coefficient: float,
    participants: int,
) -> dict[str, Any]:
    """Inequality of shares across participants.

    Gini near one means one holder owns the
    programme. Coefficient against participant
    count states concentration honestly.
    """
    gini = require_share(gini_coefficient, "gini_coefficient")
    count = require_count(participants, "participants", max_count=10_000_000)
    return verdict_result(
        (gini >= 0.6, "shares_highly_unequal"),
        (gini >= 0.4, "shares_unequal"),
        ok_state="shares_reasonably_spread",
        gini_coefficient=gini,
        participants=count,
        equal_share=round(1.0 / count, 4),
    )


def top_decile_share(
    *,
    top_decile_value: float,
    total_value: float,
) -> dict[str, Any]:
    """Share held by the top tenth of bridges.

    Defect burden concentrated in a decile
    argues for targeted programmes. Share
    against the uniform tenth states it.
    """
    top = require_nonnegative(top_decile_value, "top_decile_value", max_value=1e15)
    total = require_positive(total_value, "total_value", max_value=1e15)
    require_below(top, "top_decile_value", total, "total_value", allow_equal=True)
    share = top / total
    return verdict_result(
        (share >= 0.5, "top_decile_holds_half"),
        (share >= 0.3, "top_decile_holds_third"),
        ok_state="burden_spread",
        top_decile_share=round(share, 4),
        multiple_of_uniform=round(share / 0.1, 4),
    )


def regression_dilution(
    *,
    measurement_error_variance: float,
    true_variance: float,
) -> dict[str, Any]:
    """Attenuation from measurement error.

    Noisy condition scores flatten every
    relationship estimated from them.
    Reliability ratio states the dilution.
    """
    error = require_nonnegative(
        measurement_error_variance, "measurement_error_variance", max_value=1e15
    )
    true = require_positive(true_variance, "true_variance", max_value=1e15)
    reliability = true / (true + error)
    return verdict_result(
        (reliability < 0.5, "measurement_error_dominates"),
        (reliability < 0.8, "estimates_materially_attenuated"),
        ok_state="measurement_reliable",
        reliability_ratio=round(reliability, 4),
        attenuation_share=round(1.0 - reliability, 4),
    )


def simpson_paradox_check(
    *,
    aggregate_rate_share: float,
    subgroup_rate_share: float,
) -> dict[str, Any]:
    """Aggregate rate against subgroup rate.

    Aggregates can reverse every subgroup
    trend when mix shifts. Gap states whether
    the headline rate can be trusted.
    """
    aggregate = require_share(aggregate_rate_share, "aggregate_rate_share")
    subgroup = require_share(subgroup_rate_share, "subgroup_rate_share")
    gap = aggregate - subgroup
    return verdict_result(
        (abs(gap) >= 0.2, "aggregate_far_from_subgroups"),
        (abs(gap) >= 0.1, "mix_effects_visible"),
        ok_state="aggregate_consistent",
        rate_gap=round(gap, 4),
    )


def outlier_leverage(
    *,
    leverage_share: float,
    predictors: int,
    observations: int,
) -> dict[str, Any]:
    """Leverage of one observation on a fit.

    High leverage points drag regressions.
    Leverage against the average states
    whether one bridge rules the model.
    """
    leverage = require_share(leverage_share, "leverage_share")
    terms = require_count(predictors, "predictors", max_count=10_000)
    count = require_sample_count(observations, "observations")
    average = (terms + 1) / count
    return verdict_result(
        (leverage >= 3.0 * average, "leverage_triple_average"),
        (leverage >= 2.0 * average, "leverage_double_average"),
        ok_state="leverage_ordinary",
        average_leverage=round(average, 6),
        leverage_multiple=round(leverage / average, 4),
    )


def cooks_distance_check(
    *,
    cooks_distance: float,
    observations: int,
) -> dict[str, Any]:
    """Cook's distance influence check.

    Distance above four over n marks an
    observation worth inspecting before
    trusting coefficients.
    """
    distance = require_nonnegative(cooks_distance, "cooks_distance", max_value=1e9)
    count = require_sample_count(observations, "observations")
    threshold = 4.0 / count
    return verdict_result(
        (distance >= 1.0, "observation_dominates_fit"),
        (distance > threshold, "observation_influential"),
        ok_state="observation_ordinary",
        threshold=round(threshold, 6),
    )
