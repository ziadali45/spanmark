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
from spanmark.cli import Subparsers, _group, _leaf, command
from spanmark.store import Store
from spanmark.validation import parse_cents


def _as_of(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--as-of", required=True)


def _window(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--starts-on", required=True)
    parser.add_argument("--ends-on", required=True)


def _horizon(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--horizon-years", type=int, default=10)
    parser.add_argument("--threshold-pct", type=float, default=15.0)


def add_crew_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "crew")
    add = _leaf(group, "add", "crew_add")
    add.add_argument("--code", required=True)
    add.add_argument("--name", required=True)
    add.add_argument("--size", type=int, required=True)
    add.add_argument("--home-base", required=True)
    _leaf(group, "list", "crew_list")
    book = _leaf(group, "book", "crew_book")
    book.add_argument("crew_id", type=int)
    book.add_argument("work_order_id", type=int)
    _window(book)
    for verb, target in (("done", "done"), ("cancel", "cancelled")):
        leaf = _leaf(group, verb, f"crew_{verb}")
        leaf.add_argument("booking_id", type=int)
        leaf.set_defaults(target_status=target)
    schedule = _leaf(group, "schedule", "crew_schedule")
    schedule.add_argument("crew_id", type=int)
    _window(schedule)


@command("crew_add")
def _crew_add(store: Store, args: argparse.Namespace) -> Any:
    return crews.create_crew(
        store,
        actor=args.actor,
        code=args.code,
        name=args.name,
        size=args.size,
        home_base=args.home_base,
    )


@command("crew_list")
def _crew_list(store: Store, args: argparse.Namespace) -> Any:
    return crews.list_crews(store)


@command("crew_book")
def _crew_book(store: Store, args: argparse.Namespace) -> Any:
    return crews.book_crew(
        store,
        actor=args.actor,
        crew_id=args.crew_id,
        work_order_id=args.work_order_id,
        starts_on=args.starts_on,
        ends_on=args.ends_on,
    )


@command("crew_done")
@command("crew_cancel")
def _crew_transition(store: Store, args: argparse.Namespace) -> Any:
    return crews.transition_booking(
        store, actor=args.actor, booking_id=args.booking_id, status=args.target_status
    )


@command("crew_schedule")
def _crew_schedule(store: Store, args: argparse.Namespace) -> Any:
    return crews.crew_schedule(store, args.crew_id, starts_on=args.starts_on, ends_on=args.ends_on)


def add_document_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "document")
    register = _leaf(group, "register", "document_register")
    register.add_argument("bridge_id", type=int)
    register.add_argument("--kind", required=True, choices=documents.DOCUMENT_KINDS)
    register.add_argument("--title", required=True)
    register.add_argument("--reference", required=True)
    register.add_argument("--issued-on", required=True)
    register.add_argument("--expires-on")
    listing = _leaf(group, "list", "document_list")
    listing.add_argument("--bridge-id", type=int)
    listing.add_argument("--kind", choices=documents.DOCUMENT_KINDS)
    expiring = _leaf(group, "expiring", "document_expiring")
    _as_of(expiring)
    expiring.add_argument("--within-days", type=int, default=90)
    _leaf(group, "coverage", "document_coverage")


@command("document_register")
def _document_register(store: Store, args: argparse.Namespace) -> Any:
    return documents.register_document(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        kind=args.kind,
        title=args.title,
        reference=args.reference,
        issued_on=args.issued_on,
        expires_on=args.expires_on,
    )


@command("document_list")
def _document_list(store: Store, args: argparse.Namespace) -> Any:
    return documents.list_documents(store, bridge_id=args.bridge_id, kind=args.kind)


@command("document_expiring")
def _document_expiring(store: Store, args: argparse.Namespace) -> Any:
    return documents.expiring_documents(store, as_of=args.as_of, within_days=args.within_days)


@command("document_coverage")
def _document_coverage(store: Store, args: argparse.Namespace) -> Any:
    return documents.document_coverage(store)


def add_traffic_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "traffic")
    record = _leaf(group, "record", "traffic_record")
    record.add_argument("bridge_id", type=int)
    record.add_argument("--counted-on", required=True)
    record.add_argument("--vehicles-per-day", type=int, required=True)
    record.add_argument("--trucks-pct", type=float, required=True)
    record.add_argument("--method", required=True, choices=traffic.COUNT_METHODS)
    exposure = _leaf(group, "exposure", "traffic_exposure")
    exposure.add_argument("bridge_id", type=int)
    growth = _leaf(group, "growth", "traffic_growth")
    growth.add_argument("bridge_id", type=int)
    busiest = _leaf(group, "busiest", "traffic_busiest")
    busiest.add_argument("--limit", type=int, default=10)

    sign_group = _group(subparsers, "sign")
    install = _leaf(sign_group, "install", "sign_install")
    install.add_argument("bridge_id", type=int)
    install.add_argument("--kind", required=True, choices=signs.SIGN_KINDS)
    install.add_argument("--legend", required=True)
    install.add_argument("--installed-on", required=True)
    install.add_argument("--condition", type=int, required=True)
    listing = _leaf(sign_group, "list", "sign_list")
    listing.add_argument("--bridge-id", type=int)
    listing.add_argument("--kind", choices=signs.SIGN_KINDS)
    mismatches = _leaf(sign_group, "mismatches", "sign_mismatches")
    _as_of(mismatches)
    poor = _leaf(sign_group, "poor", "sign_poor")
    poor.add_argument("--max-condition", type=int, default=3)


@command("traffic_record")
def _traffic_record(store: Store, args: argparse.Namespace) -> Any:
    return traffic.record_count(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        counted_on=args.counted_on,
        vehicles_per_day=args.vehicles_per_day,
        trucks_pct=args.trucks_pct,
        method=args.method,
    )


@command("traffic_exposure")
def _traffic_exposure(store: Store, args: argparse.Namespace) -> Any:
    return traffic.exposure(store, args.bridge_id)


@command("traffic_growth")
def _traffic_growth(store: Store, args: argparse.Namespace) -> Any:
    return traffic.count_growth(store, args.bridge_id)


@command("traffic_busiest")
def _traffic_busiest(store: Store, args: argparse.Namespace) -> Any:
    return traffic.busiest_bridges(store, limit=args.limit)


@command("sign_install")
def _sign_install(store: Store, args: argparse.Namespace) -> Any:
    return signs.install_sign(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        kind=args.kind,
        legend=args.legend,
        installed_on=args.installed_on,
        condition=args.condition,
    )


@command("sign_list")
def _sign_list(store: Store, args: argparse.Namespace) -> Any:
    return signs.list_signs(store, bridge_id=args.bridge_id, kind=args.kind)


@command("sign_mismatches")
def _sign_mismatches(store: Store, args: argparse.Namespace) -> Any:
    return signs.posting_mismatches(store, as_of=args.as_of)


@command("sign_poor")
def _sign_poor(store: Store, args: argparse.Namespace) -> Any:
    return signs.poor_signs(store, max_condition=args.max_condition)


def add_risk_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "risk")
    bridge = _leaf(group, "bridge", "risk_bridge")
    bridge.add_argument("bridge_id", type=int)
    _as_of(bridge)
    ranking = _leaf(group, "ranking", "risk_ranking")
    _as_of(ranking)
    ranking.add_argument("--limit", type=int, default=50)
    bands = _leaf(group, "bands", "risk_bands")
    _as_of(bands)

    value_group = _group(subparsers, "value")
    replacement = _leaf(value_group, "bridge", "value_bridge")
    replacement.add_argument("bridge_id", type=int)
    _leaf(value_group, "network", "value_network")
    lifecycle = _leaf(value_group, "lifecycle", "value_lifecycle")
    lifecycle.add_argument("bridge_id", type=int)
    lifecycle.add_argument("--years", type=int, required=True)
    lifecycle.add_argument("--discount-pct", type=float, default=3.0)


@command("risk_bridge")
def _risk_bridge(store: Store, args: argparse.Namespace) -> Any:
    return risk.bridge_risk(store, args.bridge_id, as_of=args.as_of)


@command("risk_ranking")
def _risk_ranking(store: Store, args: argparse.Namespace) -> Any:
    return risk.risk_ranking(store, as_of=args.as_of, limit=args.limit)


@command("risk_bands")
def _risk_bands(store: Store, args: argparse.Namespace) -> Any:
    return risk.risk_bands(store, as_of=args.as_of)


@command("value_bridge")
def _value_bridge(store: Store, args: argparse.Namespace) -> Any:
    return economics.replacement_value(store, args.bridge_id)


@command("value_network")
def _value_network(store: Store, args: argparse.Namespace) -> Any:
    return economics.network_value(store)


@command("value_lifecycle")
def _value_lifecycle(store: Store, args: argparse.Namespace) -> Any:
    return economics.lifecycle_cost(
        store, args.bridge_id, years=args.years, discount_pct=args.discount_pct
    )


def add_material_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "material")
    add = _leaf(group, "add", "material_add")
    add.add_argument("--code", required=True)
    add.add_argument("--name", required=True)
    add.add_argument("--unit", required=True, choices=materials.MATERIAL_UNITS)
    add.add_argument("--reorder-level", type=float, default=0.0)
    add.add_argument("--unit-cost", default="0")
    listing = _leaf(group, "list", "material_list")
    listing.add_argument("--low-only", action="store_true")
    move = _leaf(group, "move", "material_move")
    move.add_argument("material_id", type=int)
    move.add_argument("--quantity", type=float, required=True)
    move.add_argument("--moved-on", required=True)
    move.add_argument("--work-order-id", type=int)
    move.add_argument("--note", default="")
    history = _leaf(group, "history", "material_history")
    history.add_argument("material_id", type=int)
    _leaf(group, "value", "material_value")

    scour_group = _group(subparsers, "scour")
    record = _leaf(scour_group, "record", "scour_record")
    record.add_argument("bridge_id", type=int)
    record.add_argument("--pier-ref", required=True)
    record.add_argument("--measured-on", required=True)
    record.add_argument("--depth-m", type=float, required=True)
    record.add_argument("--method", required=True, choices=scour.SCOUR_METHODS)
    trend = _leaf(scour_group, "trend", "scour_trend")
    trend.add_argument("bridge_id", type=int)
    trend.add_argument("--pier-ref", required=True)
    _leaf(scour_group, "alerts", "scour_alerts")
    readings = _leaf(scour_group, "list", "scour_list")
    readings.add_argument("bridge_id", type=int)


@command("material_add")
def _material_add(store: Store, args: argparse.Namespace) -> Any:
    return materials.create_material(
        store,
        actor=args.actor,
        code=args.code,
        name=args.name,
        unit=args.unit,
        reorder_level=args.reorder_level,
        unit_cost_cents=parse_cents(args.unit_cost, "unit_cost"),
    )


@command("material_list")
def _material_list(store: Store, args: argparse.Namespace) -> Any:
    return materials.list_materials(store, low_only=args.low_only)


@command("material_move")
def _material_move(store: Store, args: argparse.Namespace) -> Any:
    return materials.move_material(
        store,
        actor=args.actor,
        material_id=args.material_id,
        quantity=args.quantity,
        moved_on=args.moved_on,
        work_order_id=args.work_order_id,
        note=args.note,
    )


@command("material_history")
def _material_history(store: Store, args: argparse.Namespace) -> Any:
    return materials.material_history(store, args.material_id)


@command("material_value")
def _material_value(store: Store, args: argparse.Namespace) -> Any:
    return materials.stock_value(store)


@command("scour_record")
def _scour_record(store: Store, args: argparse.Namespace) -> Any:
    return scour.record_reading(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        pier_ref=args.pier_ref,
        measured_on=args.measured_on,
        depth_m=args.depth_m,
        method=args.method,
    )


@command("scour_trend")
def _scour_trend(store: Store, args: argparse.Namespace) -> Any:
    return scour.pier_trend(store, args.bridge_id, args.pier_ref)


@command("scour_alerts")
def _scour_alerts(store: Store, args: argparse.Namespace) -> Any:
    return scour.scour_alerts(store)


@command("scour_list")
def _scour_list(store: Store, args: argparse.Namespace) -> Any:
    return scour.list_readings(store, args.bridge_id)


def add_analytics_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "analytics")
    _leaf(group, "recurrence", "analytics_recurrence")
    _leaf(group, "estimates", "analytics_estimates")
    trend = _leaf(group, "condition-trend", "analytics_trend")
    trend.add_argument("bridge_id", type=int)
    ageing = _leaf(group, "ageing", "analytics_ageing")
    _as_of(ageing)
    impact = _leaf(group, "closure-impact", "analytics_closure_impact")
    impact.add_argument("closure_id", type=int)


@command("analytics_recurrence")
def _analytics_recurrence(store: Store, args: argparse.Namespace) -> Any:
    return analytics.defect_recurrence(store)


@command("analytics_estimates")
def _analytics_estimates(store: Store, args: argparse.Namespace) -> Any:
    return analytics.estimate_accuracy(store)


@command("analytics_trend")
def _analytics_trend(store: Store, args: argparse.Namespace) -> Any:
    return analytics.condition_trend(store, args.bridge_id)


@command("analytics_ageing")
def _analytics_ageing(store: Store, args: argparse.Namespace) -> Any:
    return analytics.defect_ageing(store, as_of=args.as_of)


@command("analytics_closure_impact")
def _analytics_closure_impact(store: Store, args: argparse.Namespace) -> Any:
    return analytics.closure_impact(store, args.closure_id)


def add_demo_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "demo")
    _leaf(group, "seed", "demo_seed")

    audit_group = _group(subparsers, "audit")
    _leaf(audit_group, "actors", "audit_actors")
    history = _leaf(audit_group, "history", "audit_history")
    history.add_argument("entity")
    history.add_argument("entity_id", type=int)
    between = _leaf(audit_group, "between", "audit_between")
    _window(between)
    recent = _leaf(audit_group, "recent", "audit_recent")
    recent.add_argument("--limit", type=int, default=50)


@command("demo_seed")
def _demo_seed(store: Store, args: argparse.Namespace) -> Any:
    return demo.seed_demo(store, actor=args.actor)


@command("audit_actors")
def _audit_actors(store: Store, args: argparse.Namespace) -> Any:
    return audit_report.actor_activity(store)


@command("audit_history")
def _audit_history(store: Store, args: argparse.Namespace) -> Any:
    return audit_report.entity_history(store, entity=args.entity, entity_id=args.entity_id)


@command("audit_between")
def _audit_between(store: Store, args: argparse.Namespace) -> Any:
    return audit_report.actions_between(store, starts_on=args.starts_on, ends_on=args.ends_on)


@command("audit_recent")
def _audit_recent(store: Store, args: argparse.Namespace) -> Any:
    return audit_report.recent_actions(store, limit=args.limit)


def add_system_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "system")
    _leaf(group, "health", "system_health")
    _leaf(group, "metrics", "system_metrics")


@command("system_health")
def _system_health(store: Store, args: argparse.Namespace) -> Any:
    return health.require_healthy(store)


@command("system_metrics")
def _system_metrics(store: Store, args: argparse.Namespace) -> Any:
    return observability.metrics_text().rstrip("\n")


def add_notification_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "notify")
    digest = _leaf(group, "digest", "notify_digest")
    _as_of(digest)
    digest.add_argument("--horizon-days", type=int, default=90)


@command("notify_digest")
def _notify_digest(store: Store, args: argparse.Namespace) -> Any:
    return notifications.digest_text(store, as_of=args.as_of, horizon_days=args.horizon_days)


def add_scheduling_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "schedule")
    contractor = _leaf(group, "contractor", "schedule_contractor")
    contractor.add_argument("contractor_id", type=int)
    _window(contractor)
    _leaf(group, "overlaps", "schedule_overlaps")
    bridge = _leaf(group, "bridge", "schedule_bridge")
    bridge.add_argument("bridge_id", type=int)
    _window(bridge)

    renewal_group = _group(subparsers, "renewal")
    candidates = _leaf(renewal_group, "candidates", "renewal_candidates")
    _horizon(candidates)
    programme = _leaf(renewal_group, "programme", "renewal_programme")
    _horizon(programme)


@command("schedule_contractor")
def _schedule_contractor(store: Store, args: argparse.Namespace) -> Any:
    return scheduling.contractor_calendar(
        store, args.contractor_id, starts_on=args.starts_on, ends_on=args.ends_on
    )


@command("schedule_overlaps")
def _schedule_overlaps(store: Store, args: argparse.Namespace) -> Any:
    return scheduling.contractor_overlaps(store)


@command("schedule_bridge")
def _schedule_bridge(store: Store, args: argparse.Namespace) -> Any:
    return scheduling.bridge_work_calendar(
        store, args.bridge_id, starts_on=args.starts_on, ends_on=args.ends_on
    )


@command("renewal_candidates")
def _renewal_candidates(store: Store, args: argparse.Namespace) -> Any:
    return renewal.renewal_candidates(
        store, horizon_years=args.horizon_years, threshold_pct=args.threshold_pct
    )


@command("renewal_programme")
def _renewal_programme(store: Store, args: argparse.Namespace) -> Any:
    return renewal.renewal_programme(
        store, horizon_years=args.horizon_years, threshold_pct=args.threshold_pct
    )


def add_comparison_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "compare")
    bridges = _leaf(group, "bridges", "compare_bridges")
    bridges.add_argument("bridge_ids", nargs="+", type=int)
    _as_of(bridges)


@command("compare_bridges")
def _compare_bridges(store: Store, args: argparse.Namespace) -> Any:
    return comparison.compare_bridges(store, args.bridge_ids, as_of=args.as_of)


def add_cost_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "cost")
    inspection = _leaf(group, "inspection", "cost_inspection")
    inspection.add_argument("bridge_id", type=int)
    inspection.add_argument("--kind", required=True)
    programme = _leaf(group, "programme", "cost_programme")
    programme.add_argument("--kind", required=True)


@command("cost_inspection")
def _cost_inspection(store: Store, args: argparse.Namespace) -> Any:
    return inspection_cost.estimate_inspection(store, args.bridge_id, kind=args.kind)


@command("cost_programme")
def _cost_programme(store: Store, args: argparse.Namespace) -> Any:
    return inspection_cost.programme_cost(store, kind=args.kind)


def add_history_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "history")
    element = _leaf(group, "element", "history_element")
    element.add_argument("element_id", type=int)
    bridge = _leaf(group, "bridge-elements", "history_bridge_elements")
    bridge.add_argument("bridge_id", type=int)


@command("history_element")
def _history_element(store: Store, args: argparse.Namespace) -> Any:
    return element_history.element_timeline(store, args.element_id)


@command("history_bridge_elements")
def _history_bridge_elements(store: Store, args: argparse.Namespace) -> Any:
    return element_history.bridge_element_summary(store, args.bridge_id)


def add_outlook_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "outlook")
    budget = _leaf(group, "budget", "outlook_budget")
    budget.add_argument("--fiscal-year", type=int, required=True)
    investment = _leaf(group, "investment", "outlook_investment")
    investment.add_argument("--fiscal-year", type=int, required=True)


@command("outlook_budget")
def _outlook_budget(store: Store, args: argparse.Namespace) -> Any:
    return outlook.budget_outlook(store, fiscal_year=args.fiscal_year)


@command("outlook_investment")
def _outlook_investment(store: Store, args: argparse.Namespace) -> Any:
    return outlook.investment_outlook(store, fiscal_year=args.fiscal_year)
