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
    _filtered_list_leaf,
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
    forward,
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


forward("crew_add", crews.create_crew, "actor", "code", "name", "size", "home_base")
forward("crew_list", crews.list_crews)
forward(
    "crew_book",
    crews.book_crew,
    "actor",
    "crew_id",
    "work_order_id",
    "starts_on",
    "ends_on",
)


@command("crew_done")
@command("crew_cancel")
def _crew_transition(store: Store, args: argparse.Namespace) -> Any:
    return crews.transition_booking(
        store, actor=args.actor, booking_id=args.booking_id, status=args.target_status
    )


forward("crew_schedule", crews.crew_schedule, ".crew_id", "starts_on", "ends_on")


def add_document_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "document")
    register = _leaf(group, "register", "document_register")
    _ids(register, "bridge_id")
    _choice(register, "--kind", documents.DOCUMENT_KINDS, required=True)
    _required(register, "--title", "--reference", "--issued-on")
    _optional(register, "--expires-on")
    listing = _filtered_list_leaf(group, "document_list")
    _choice(listing, "--kind", documents.DOCUMENT_KINDS)
    expiring = _leaf(group, "expiring", "document_expiring")
    _required(expiring, "--as-of")
    _int_default(expiring, "--within-days", 90)
    _leaf(group, "coverage", "document_coverage")


forward(
    "document_register",
    documents.register_document,
    "actor",
    "bridge_id",
    "kind",
    "title",
    "reference",
    "issued_on",
    "expires_on",
)
forward("document_list", documents.list_documents, "bridge_id", "kind")
forward("document_expiring", documents.expiring_documents, "as_of", "within_days")
forward("document_coverage", documents.document_coverage)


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
    listing = _filtered_list_leaf(sign_group, "sign_list")
    _choice(listing, "--kind", signs.SIGN_KINDS)
    mismatches = _leaf(sign_group, "mismatches", "sign_mismatches")
    _required(mismatches, "--as-of")
    _int_default(_leaf(sign_group, "poor", "sign_poor"), "--max-condition", 3)


forward(
    "traffic_record",
    traffic.record_count,
    "actor",
    "bridge_id",
    "counted_on",
    "vehicles_per_day",
    "trucks_pct",
    "method",
)
forward("traffic_exposure", traffic.exposure, ".bridge_id")
forward("traffic_growth", traffic.count_growth, ".bridge_id")
forward("traffic_busiest", traffic.busiest_bridges, "limit")


forward(
    "sign_install",
    signs.install_sign,
    "actor",
    "bridge_id",
    "kind",
    "legend",
    "installed_on",
    "condition",
)
forward("sign_list", signs.list_signs, "bridge_id", "kind")
forward("sign_mismatches", signs.posting_mismatches, "as_of")
forward("sign_poor", signs.poor_signs, "max_condition")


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


forward("risk_bridge", risk.bridge_risk, ".bridge_id", "as_of")
forward("risk_ranking", risk.risk_ranking, "as_of", "limit")
forward("risk_bands", risk.risk_bands, "as_of")
forward("value_bridge", economics.replacement_value, ".bridge_id")
forward("value_network", economics.network_value)
forward("value_lifecycle", economics.lifecycle_cost, ".bridge_id", "years", "discount_pct")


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
forward("material_list", materials.list_materials, "low_only")
forward(
    "material_move",
    materials.move_material,
    "actor",
    "material_id",
    "quantity",
    "moved_on",
    "work_order_id",
    "note",
)
forward("material_history", materials.material_history, ".material_id")
forward("material_value", materials.stock_value)


forward(
    "scour_record",
    scour.record_reading,
    "actor",
    "bridge_id",
    "pier_ref",
    "measured_on",
    "depth_m",
    "method",
)
forward("scour_trend", scour.pier_trend, ".bridge_id", ".pier_ref")
forward("scour_alerts", scour.scour_alerts)
forward("scour_list", scour.list_readings, ".bridge_id")


def add_analytics_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "analytics")
    _leaf(group, "recurrence", "analytics_recurrence")
    _leaf(group, "estimates", "analytics_estimates")
    trend = _leaf(group, "condition-trend", "analytics_trend")
    _ids(trend, "bridge_id")
    transitions = _leaf(group, "condition-transitions", "analytics_transitions")
    _ids(transitions, "bridge_id")
    ageing = _leaf(group, "ageing", "analytics_ageing")
    _required(ageing, "--as-of")
    impact = _leaf(group, "closure-impact", "analytics_closure_impact")
    _ids(impact, "closure_id")
    _leaf(group, "latency", "analytics_latency")
    _leaf(group, "severity", "analytics_severity")
    _leaf(group, "cycle-time", "analytics_cycle_time")


forward("analytics_recurrence", analytics.defect_recurrence)
forward("analytics_estimates", analytics.estimate_accuracy)
forward("analytics_trend", analytics.condition_trend, ".bridge_id")
forward("analytics_transitions", analytics.condition_transitions, ".bridge_id")
forward("analytics_ageing", analytics.defect_ageing, "as_of")
forward("analytics_closure_impact", analytics.closure_impact, ".closure_id")
forward("analytics_latency", analytics.inspection_latency)
forward("analytics_severity", analytics.defect_severity_mix)
forward("analytics_cycle_time", analytics.work_order_cycle_time)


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


forward("demo_seed", demo.seed_demo, "actor")
forward("audit_actors", audit_report.actor_activity)
forward("audit_history", audit_report.entity_history, "entity", "entity_id")
forward("audit_between", audit_report.actions_between, "starts_on", "ends_on")
forward("audit_recent", audit_report.recent_actions, "limit")


def add_system_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "system")
    _leaf(group, "health", "system_health")
    _leaf(group, "metrics", "system_metrics")


forward("system_health", health.require_healthy)
delegate("system_metrics", lambda store, args: observability.metrics_text().rstrip("\n"))


def add_notification_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "notify")
    digest = _leaf(group, "digest", "notify_digest")
    _required(digest, "--as-of")
    _int_default(digest, "--horizon-days", 90)


forward("notify_digest", notifications.digest_text, "as_of", "horizon_days")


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


forward(
    "schedule_contractor", scheduling.contractor_calendar, ".contractor_id", "starts_on", "ends_on"
)
forward("schedule_overlaps", scheduling.contractor_overlaps)
forward("schedule_bridge", scheduling.bridge_work_calendar, ".bridge_id", "starts_on", "ends_on")
forward("renewal_candidates", renewal.renewal_candidates, "horizon_years", "threshold_pct")
forward("renewal_programme", renewal.renewal_programme, "horizon_years", "threshold_pct")


def add_comparison_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "compare")
    bridges = _leaf(group, "bridges", "compare_bridges")
    bridges.add_argument("bridge_ids", nargs="+", type=int)
    _required(bridges, "--as-of")


forward("compare_bridges", comparison.compare_bridges, ".bridge_ids", "as_of")


def add_cost_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "cost")
    inspection = _leaf(group, "inspection", "cost_inspection")
    _ids(inspection, "bridge_id")
    _required(inspection, "--kind")
    programme = _leaf(group, "programme", "cost_programme")
    _required(programme, "--kind")


forward("cost_inspection", inspection_cost.estimate_inspection, ".bridge_id", "kind")
forward("cost_programme", inspection_cost.programme_cost, "kind")


def add_history_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "history")
    element = _leaf(group, "element", "history_element")
    _ids(element, "element_id")
    bridge = _leaf(group, "bridge-elements", "history_bridge_elements")
    _ids(bridge, "bridge_id")


forward("history_element", element_history.element_timeline, ".element_id")
forward("history_bridge_elements", element_history.bridge_element_summary, ".bridge_id")


def add_outlook_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "outlook")
    budget = _leaf(group, "budget", "outlook_budget")
    _required_int(budget, "--fiscal-year")
    investment = _leaf(group, "investment", "outlook_investment")
    _required_int(investment, "--fiscal-year")


forward("outlook_budget", outlook.budget_outlook, "fiscal_year")
forward("outlook_investment", outlook.investment_outlook, "fiscal_year")
