"""CLI commands for crews, documents, and later register views.

Kept apart from cli_ops so each command module stays reviewable;
registration happens on import from cli.build_parser's module load.
"""

from __future__ import annotations

import argparse
from typing import Any

from spanmark import (
    analytics,
    audit_report,
    comparison,
    crews,
    demo,
    documents,
    economics,
    element_history,
    health,
    inspection_cost,
    materials,
    notifications,
    observability,
    outlook,
    renewal,
    risk,
    scheduling,
    scour,
    signs,
    traffic,
)
from spanmark.cli import (
    Subparsers,
    _choice,
    _group,
    _ids,
    _int_default,
    _leaf,
    _optional,
    _optional_int,
    _required,
    _required_float,
    _required_int,
    command,
    delegate,
)
from spanmark.store import Store
from spanmark.validation import parse_cents


def _horizon(parser: argparse.ArgumentParser) -> None:
    _int_default(parser, "--horizon-years", 10)
    parser.add_argument("--threshold-pct", type=float, default=15.0)


def add_crew_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "crew")
    add = _leaf(group, "add", "crew_add")
    _required(add, "--code", "--name", "--home-base")
    _required_int(add, "--size")
    _leaf(group, "list", "crew_list")
    book = _leaf(group, "book", "crew_book")
    _ids(book, "crew_id", "work_order_id")
    _required(book, "--starts-on", "--ends-on")
    for verb, target in (("done", "done"), ("cancel", "cancelled")):
        leaf = _leaf(group, verb, f"crew_{verb}")
        _ids(leaf, "booking_id")
        leaf.set_defaults(target_status=target)
    schedule = _leaf(group, "schedule", "crew_schedule")
    _ids(schedule, "crew_id")
    _required(schedule, "--starts-on", "--ends-on")


delegate(
    "crew_add",
    lambda store, args: crews.create_crew(
        store,
        actor=args.actor,
        code=args.code,
        name=args.name,
        size=args.size,
        home_base=args.home_base,
    ),
)
delegate("crew_list", lambda store, args: crews.list_crews(store))
delegate(
    "crew_book",
    lambda store, args: crews.book_crew(
        store,
        actor=args.actor,
        crew_id=args.crew_id,
        work_order_id=args.work_order_id,
        starts_on=args.starts_on,
        ends_on=args.ends_on,
    ),
)


@command("crew_done")
@command("crew_cancel")
def _crew_transition(store: Store, args: argparse.Namespace) -> Any:
    return crews.transition_booking(
        store, actor=args.actor, booking_id=args.booking_id, status=args.target_status
    )


delegate(
    "crew_schedule",
    lambda store, args: crews.crew_schedule(
        store, args.crew_id, starts_on=args.starts_on, ends_on=args.ends_on
    ),
)


def add_document_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "document")
    register = _leaf(group, "register", "document_register")
    _ids(register, "bridge_id")
    _choice(register, "--kind", documents.DOCUMENT_KINDS, required=True)
    _required(register, "--title", "--reference", "--issued-on")
    _optional(register, "--expires-on")
    listing = _leaf(group, "list", "document_list")
    _optional_int(listing, "--bridge-id")
    _choice(listing, "--kind", documents.DOCUMENT_KINDS)
    expiring = _leaf(group, "expiring", "document_expiring")
    _required(expiring, "--as-of")
    _int_default(expiring, "--within-days", 90)
    _leaf(group, "coverage", "document_coverage")


delegate(
    "document_register",
    lambda store, args: documents.register_document(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        kind=args.kind,
        title=args.title,
        reference=args.reference,
        issued_on=args.issued_on,
        expires_on=args.expires_on,
    ),
)
delegate(
    "document_list",
    lambda store, args: documents.list_documents(store, bridge_id=args.bridge_id, kind=args.kind),
)
delegate(
    "document_expiring",
    lambda store, args: documents.expiring_documents(
        store, as_of=args.as_of, within_days=args.within_days
    ),
)
delegate("document_coverage", lambda store, args: documents.document_coverage(store))


def add_traffic_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "traffic")
    record = _leaf(group, "record", "traffic_record")
    _ids(record, "bridge_id")
    _required(record, "--counted-on")
    _required_int(record, "--vehicles-per-day")
    _required_float(record, "--trucks-pct")
    _choice(record, "--method", traffic.COUNT_METHODS, required=True)
    exposure = _leaf(group, "exposure", "traffic_exposure")
    _ids(exposure, "bridge_id")
    growth = _leaf(group, "growth", "traffic_growth")
    _ids(growth, "bridge_id")
    _int_default(_leaf(group, "busiest", "traffic_busiest"), "--limit", 10)

    sign_group = _group(subparsers, "sign")
    install = _leaf(sign_group, "install", "sign_install")
    _ids(install, "bridge_id")
    _choice(install, "--kind", signs.SIGN_KINDS, required=True)
    _required(install, "--legend", "--installed-on")
    _required_int(install, "--condition")
    listing = _leaf(sign_group, "list", "sign_list")
    _optional_int(listing, "--bridge-id")
    _choice(listing, "--kind", signs.SIGN_KINDS)
    mismatches = _leaf(sign_group, "mismatches", "sign_mismatches")
    _required(mismatches, "--as-of")
    _int_default(_leaf(sign_group, "poor", "sign_poor"), "--max-condition", 3)


delegate(
    "traffic_record",
    lambda store, args: traffic.record_count(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        counted_on=args.counted_on,
        vehicles_per_day=args.vehicles_per_day,
        trucks_pct=args.trucks_pct,
        method=args.method,
    ),
)
delegate("traffic_exposure", lambda store, args: traffic.exposure(store, args.bridge_id))
delegate("traffic_growth", lambda store, args: traffic.count_growth(store, args.bridge_id))
delegate("traffic_busiest", lambda store, args: traffic.busiest_bridges(store, limit=args.limit))


delegate(
    "sign_install",
    lambda store, args: signs.install_sign(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        kind=args.kind,
        legend=args.legend,
        installed_on=args.installed_on,
        condition=args.condition,
    ),
)
delegate(
    "sign_list",
    lambda store, args: signs.list_signs(store, bridge_id=args.bridge_id, kind=args.kind),
)
delegate("sign_mismatches", lambda store, args: signs.posting_mismatches(store, as_of=args.as_of))
delegate("sign_poor", lambda store, args: signs.poor_signs(store, max_condition=args.max_condition))


def add_risk_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "risk")
    bridge = _leaf(group, "bridge", "risk_bridge")
    _ids(bridge, "bridge_id")
    _required(bridge, "--as-of")
    ranking = _leaf(group, "ranking", "risk_ranking")
    _required(ranking, "--as-of")
    _int_default(ranking, "--limit", 50)
    bands = _leaf(group, "bands", "risk_bands")
    _required(bands, "--as-of")

    value_group = _group(subparsers, "value")
    replacement = _leaf(value_group, "bridge", "value_bridge")
    _ids(replacement, "bridge_id")
    _leaf(value_group, "network", "value_network")
    lifecycle = _leaf(value_group, "lifecycle", "value_lifecycle")
    _ids(lifecycle, "bridge_id")
    _required_int(lifecycle, "--years")
    lifecycle.add_argument("--discount-pct", type=float, default=3.0)


delegate(
    "risk_bridge", lambda store, args: risk.bridge_risk(store, args.bridge_id, as_of=args.as_of)
)
delegate(
    "risk_ranking",
    lambda store, args: risk.risk_ranking(store, as_of=args.as_of, limit=args.limit),
)
delegate("risk_bands", lambda store, args: risk.risk_bands(store, as_of=args.as_of))
delegate("value_bridge", lambda store, args: economics.replacement_value(store, args.bridge_id))
delegate("value_network", lambda store, args: economics.network_value(store))
delegate(
    "value_lifecycle",
    lambda store, args: economics.lifecycle_cost(
        store, args.bridge_id, years=args.years, discount_pct=args.discount_pct
    ),
)


def add_material_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "material")
    add = _leaf(group, "add", "material_add")
    _required(add, "--code", "--name")
    _choice(add, "--unit", materials.MATERIAL_UNITS, required=True)
    add.add_argument("--reorder-level", type=float, default=0.0)
    add.add_argument("--unit-cost", default="0")
    listing = _leaf(group, "list", "material_list")
    listing.add_argument("--low-only", action="store_true")
    move = _leaf(group, "move", "material_move")
    _ids(move, "material_id")
    _required_float(move, "--quantity")
    _required(move, "--moved-on")
    _optional_int(move, "--work-order-id")
    move.add_argument("--note", default="")
    history = _leaf(group, "history", "material_history")
    _ids(history, "material_id")
    _leaf(group, "value", "material_value")

    scour_group = _group(subparsers, "scour")
    record = _leaf(scour_group, "record", "scour_record")
    _ids(record, "bridge_id")
    _required(record, "--pier-ref", "--measured-on")
    _required_float(record, "--depth-m")
    _choice(record, "--method", scour.SCOUR_METHODS, required=True)
    trend = _leaf(scour_group, "trend", "scour_trend")
    _ids(trend, "bridge_id")
    _required(trend, "--pier-ref")
    _leaf(scour_group, "alerts", "scour_alerts")
    readings = _leaf(scour_group, "list", "scour_list")
    _ids(readings, "bridge_id")


delegate(
    "material_add",
    lambda store, args: materials.create_material(
        store,
        actor=args.actor,
        code=args.code,
        name=args.name,
        unit=args.unit,
        reorder_level=args.reorder_level,
        unit_cost_cents=parse_cents(args.unit_cost, "unit_cost"),
    ),
)
delegate(
    "material_list", lambda store, args: materials.list_materials(store, low_only=args.low_only)
)
delegate(
    "material_move",
    lambda store, args: materials.move_material(
        store,
        actor=args.actor,
        material_id=args.material_id,
        quantity=args.quantity,
        moved_on=args.moved_on,
        work_order_id=args.work_order_id,
        note=args.note,
    ),
)
delegate(
    "material_history", lambda store, args: materials.material_history(store, args.material_id)
)
delegate("material_value", lambda store, args: materials.stock_value(store))


delegate(
    "scour_record",
    lambda store, args: scour.record_reading(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        pier_ref=args.pier_ref,
        measured_on=args.measured_on,
        depth_m=args.depth_m,
        method=args.method,
    ),
)
delegate("scour_trend", lambda store, args: scour.pier_trend(store, args.bridge_id, args.pier_ref))
delegate("scour_alerts", lambda store, args: scour.scour_alerts(store))
delegate("scour_list", lambda store, args: scour.list_readings(store, args.bridge_id))


def add_analytics_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "analytics")
    _leaf(group, "recurrence", "analytics_recurrence")
    _leaf(group, "estimates", "analytics_estimates")
    trend = _leaf(group, "condition-trend", "analytics_trend")
    _ids(trend, "bridge_id")
    ageing = _leaf(group, "ageing", "analytics_ageing")
    _required(ageing, "--as-of")
    impact = _leaf(group, "closure-impact", "analytics_closure_impact")
    _ids(impact, "closure_id")


delegate("analytics_recurrence", lambda store, args: analytics.defect_recurrence(store))
delegate("analytics_estimates", lambda store, args: analytics.estimate_accuracy(store))
delegate("analytics_trend", lambda store, args: analytics.condition_trend(store, args.bridge_id))
delegate("analytics_ageing", lambda store, args: analytics.defect_ageing(store, as_of=args.as_of))
delegate(
    "analytics_closure_impact",
    lambda store, args: analytics.closure_impact(store, args.closure_id),
)


def add_demo_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "demo")
    _leaf(group, "seed", "demo_seed")

    audit_group = _group(subparsers, "audit")
    _leaf(audit_group, "actors", "audit_actors")
    history = _leaf(audit_group, "history", "audit_history")
    _optional(history, "entity")
    _ids(history, "entity_id")
    between = _leaf(audit_group, "between", "audit_between")
    _required(between, "--starts-on", "--ends-on")
    _int_default(_leaf(audit_group, "recent", "audit_recent"), "--limit", 50)


delegate("demo_seed", lambda store, args: demo.seed_demo(store, actor=args.actor))
delegate("audit_actors", lambda store, args: audit_report.actor_activity(store))
delegate(
    "audit_history",
    lambda store, args: audit_report.entity_history(
        store, entity=args.entity, entity_id=args.entity_id
    ),
)
delegate(
    "audit_between",
    lambda store, args: audit_report.actions_between(
        store, starts_on=args.starts_on, ends_on=args.ends_on
    ),
)
delegate("audit_recent", lambda store, args: audit_report.recent_actions(store, limit=args.limit))


def add_system_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "system")
    _leaf(group, "health", "system_health")
    _leaf(group, "metrics", "system_metrics")


delegate("system_health", lambda store, args: health.require_healthy(store))
delegate("system_metrics", lambda store, args: observability.metrics_text().rstrip("\n"))


def add_notification_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "notify")
    digest = _leaf(group, "digest", "notify_digest")
    _required(digest, "--as-of")
    _int_default(digest, "--horizon-days", 90)


delegate(
    "notify_digest",
    lambda store, args: notifications.digest_text(
        store, as_of=args.as_of, horizon_days=args.horizon_days
    ),
)


def add_scheduling_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "schedule")
    contractor = _leaf(group, "contractor", "schedule_contractor")
    _ids(contractor, "contractor_id")
    _required(contractor, "--starts-on", "--ends-on")
    _leaf(group, "overlaps", "schedule_overlaps")
    bridge = _leaf(group, "bridge", "schedule_bridge")
    _ids(bridge, "bridge_id")
    _required(bridge, "--starts-on", "--ends-on")

    renewal_group = _group(subparsers, "renewal")
    candidates = _leaf(renewal_group, "candidates", "renewal_candidates")
    _horizon(candidates)
    programme = _leaf(renewal_group, "programme", "renewal_programme")
    _horizon(programme)


delegate(
    "schedule_contractor",
    lambda store, args: scheduling.contractor_calendar(
        store, args.contractor_id, starts_on=args.starts_on, ends_on=args.ends_on
    ),
)
delegate("schedule_overlaps", lambda store, args: scheduling.contractor_overlaps(store))
delegate(
    "schedule_bridge",
    lambda store, args: scheduling.bridge_work_calendar(
        store, args.bridge_id, starts_on=args.starts_on, ends_on=args.ends_on
    ),
)
delegate(
    "renewal_candidates",
    lambda store, args: renewal.renewal_candidates(
        store, horizon_years=args.horizon_years, threshold_pct=args.threshold_pct
    ),
)
delegate(
    "renewal_programme",
    lambda store, args: renewal.renewal_programme(
        store, horizon_years=args.horizon_years, threshold_pct=args.threshold_pct
    ),
)


def add_comparison_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "compare")
    bridges = _leaf(group, "bridges", "compare_bridges")
    bridges.add_argument("bridge_ids", nargs="+", type=int)
    _required(bridges, "--as-of")


delegate(
    "compare_bridges",
    lambda store, args: comparison.compare_bridges(store, args.bridge_ids, as_of=args.as_of),
)


def add_cost_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "cost")
    inspection = _leaf(group, "inspection", "cost_inspection")
    _ids(inspection, "bridge_id")
    _required(inspection, "--kind")
    programme = _leaf(group, "programme", "cost_programme")
    _required(programme, "--kind")


delegate(
    "cost_inspection",
    lambda store, args: inspection_cost.estimate_inspection(store, args.bridge_id, kind=args.kind),
)
delegate(
    "cost_programme", lambda store, args: inspection_cost.programme_cost(store, kind=args.kind)
)


def add_history_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "history")
    element = _leaf(group, "element", "history_element")
    _ids(element, "element_id")
    bridge = _leaf(group, "bridge-elements", "history_bridge_elements")
    _ids(bridge, "bridge_id")


delegate(
    "history_element", lambda store, args: element_history.element_timeline(store, args.element_id)
)
delegate(
    "history_bridge_elements",
    lambda store, args: element_history.bridge_element_summary(store, args.bridge_id),
)


def add_outlook_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "outlook")
    budget = _leaf(group, "budget", "outlook_budget")
    _required_int(budget, "--fiscal-year")
    investment = _leaf(group, "investment", "outlook_investment")
    _required_int(investment, "--fiscal-year")


delegate(
    "outlook_budget",
    lambda store, args: outlook.budget_outlook(store, fiscal_year=args.fiscal_year),
)
delegate(
    "outlook_investment",
    lambda store, args: outlook.investment_outlook(store, fiscal_year=args.fiscal_year),
)
