"""CLI commands for operations: inspections, defects, ratings, work,
closures, budgets, reports, and transfer. Registration happens on
import; cli.build_parser imports this module before parsing."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from spanmark import (
    budgets,
    closures,
    csv_transfer,
    defects,
    findings,
    forecast,
    inspections,
    performance,
    permits,
    planning,
    portfolio,
    prioritisation,
    programme,
    quality,
    ratings,
    reports,
    transfer,
    work_orders,
)
from spanmark.cli import (
    Subparsers,
    _choice,
    _group,
    _ids,
    _int_default,
    _leaf,
    _optional,
    _optional_float,
    _optional_int,
    _required,
    _required_float,
    _required_int,
    command,
)
from spanmark.errors import EnvironmentError_
from spanmark.store import Store
from spanmark.validation import parse_cents


def add_inspection_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "inspection")
    schedule = _leaf(group, "schedule", "inspection_schedule")
    _ids(schedule, "bridge_id")
    _choice(schedule, "--kind", inspections.INSPECTION_KINDS, required=True)
    _required(schedule, "--inspector", "--scheduled-on", "--due-on")
    for verb in ("start", "cancel"):
        leaf = _leaf(group, verb, f"inspection_{verb}")
        _ids(leaf, "inspection_id")
    complete = _leaf(group, "complete", "inspection_complete")
    _ids(complete, "inspection_id")
    _required(complete, "--completed-on")
    _required_int(complete, "--condition")
    complete.add_argument("--notes", default="")
    listing = _leaf(group, "list", "inspection_list")
    _optional_int(listing, "--bridge-id")
    _choice(listing, "--status", inspections.INSPECTION_STATUSES)
    overdue = _leaf(group, "overdue", "inspection_overdue")
    _required(overdue, "--as-of")


@command("inspection_schedule")
def _inspection_schedule(store: Store, args: argparse.Namespace) -> Any:
    return inspections.schedule_inspection(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        kind=args.kind,
        inspector=args.inspector,
        scheduled_on=args.scheduled_on,
        due_on=args.due_on,
    )


@command("inspection_start")
def _inspection_start(store: Store, args: argparse.Namespace) -> Any:
    return inspections.start_inspection(store, actor=args.actor, inspection_id=args.inspection_id)


@command("inspection_cancel")
def _inspection_cancel(store: Store, args: argparse.Namespace) -> Any:
    return inspections.cancel_inspection(store, actor=args.actor, inspection_id=args.inspection_id)


@command("inspection_complete")
def _inspection_complete(store: Store, args: argparse.Namespace) -> Any:
    return inspections.complete_inspection(
        store,
        actor=args.actor,
        inspection_id=args.inspection_id,
        completed_on=args.completed_on,
        condition=args.condition,
        notes=args.notes,
    )


@command("inspection_list")
def _inspection_list(store: Store, args: argparse.Namespace) -> Any:
    return inspections.list_inspections(store, bridge_id=args.bridge_id, status=args.status)


@command("inspection_overdue")
def _inspection_overdue(store: Store, args: argparse.Namespace) -> Any:
    return inspections.overdue_inspections(store, as_of=args.as_of)


def add_defect_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "defect")
    report = _leaf(group, "report", "defect_report")
    _ids(report, "element_id")
    _choice(report, "--category", defects.DEFECT_CATEGORIES, required=True)
    _required_int(report, "--severity")
    _required(report, "--discovered-on", "--description")
    report.add_argument("--estimated-cost", default="0")
    _optional_int(report, "--inspection-id")
    status = _leaf(group, "status", "defect_status")
    _ids(status, "defect_id")
    _choice(status, "status", defects.DEFECT_STATUSES)
    listing = _leaf(group, "list", "defect_list")
    _optional_int(listing, "--bridge-id", "--max-severity")
    _choice(listing, "--status", defects.DEFECT_STATUSES)


@command("defect_report")
def _defect_report(store: Store, args: argparse.Namespace) -> Any:
    return defects.report_defect(
        store,
        actor=args.actor,
        element_id=args.element_id,
        category=args.category,
        severity=args.severity,
        discovered_on=args.discovered_on,
        description=args.description,
        estimated_cost_cents=parse_cents(args.estimated_cost, "estimated_cost"),
        inspection_id=args.inspection_id,
    )


@command("defect_status")
def _defect_status(store: Store, args: argparse.Namespace) -> Any:
    return defects.transition_defect(
        store, actor=args.actor, defect_id=args.defect_id, status=args.status
    )


@command("defect_list")
def _defect_list(store: Store, args: argparse.Namespace) -> Any:
    return defects.list_defects(
        store,
        bridge_id=args.bridge_id,
        status=args.status,
        max_severity=args.max_severity,
    )


def add_rating_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "rating")
    record = _leaf(group, "record", "rating_record")
    _ids(record, "bridge_id")
    _choice(record, "--method", ratings.RATING_METHODS, required=True)
    _required_float(record, "--inventory-t", "--operating-t")
    _optional_float(record, "--posted-t")
    _required(record, "--engineer", "--effective-on", "--expires-on")
    current = _leaf(group, "current", "rating_current")
    _ids(current, "bridge_id")
    _required(current, "--as-of")
    listing = _leaf(group, "list", "rating_list")
    _ids(listing, "bridge_id")
    expiring = _leaf(group, "expiring", "rating_expiring")
    _required(expiring, "--as-of")
    _int_default(expiring, "--within-days", 90)


@command("rating_record")
def _rating_record(store: Store, args: argparse.Namespace) -> Any:
    return ratings.record_rating(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        method=args.method,
        inventory_t=args.inventory_t,
        operating_t=args.operating_t,
        posted_t=args.posted_t,
        engineer=args.engineer,
        effective_on=args.effective_on,
        expires_on=args.expires_on,
    )


@command("rating_current")
def _rating_current(store: Store, args: argparse.Namespace) -> Any:
    result = ratings.current_rating(store, args.bridge_id, as_of=args.as_of)
    if result is None:
        return {"bridge_id": args.bridge_id, "current_rating": None}
    return result


@command("rating_list")
def _rating_list(store: Store, args: argparse.Namespace) -> Any:
    return ratings.list_ratings(store, args.bridge_id)


@command("rating_expiring")
def _rating_expiring(store: Store, args: argparse.Namespace) -> Any:
    return ratings.expiring_ratings(store, as_of=args.as_of, within_days=args.within_days)


def add_work_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "work")
    create = _leaf(group, "create", "work_create")
    _required(create, "--code", "--title", "--estimated-cost")
    _ids(create, "bridge_id")
    _choice(create, "--priority", work_orders.PRIORITIES, required=True)
    _optional_int(create, "--defect-id", "--budget-id")
    _optional(create, "--planned-start", "--planned-end")
    for verb in ("approve", "start", "cancel"):
        leaf = _leaf(group, verb, f"work_{verb}")
        _ids(leaf, "order_id")
    assign = _leaf(group, "assign", "work_assign")
    _ids(assign, "order_id", "contractor_id")
    _required(assign, "--start-on")
    complete = _leaf(group, "complete", "work_complete")
    _ids(complete, "order_id")
    _required(complete, "--actual-cost", "--completed-on")
    listing = _leaf(group, "list", "work_list")
    _optional_int(listing, "--bridge-id")
    _choice(listing, "--status", work_orders.WORK_STATUSES)
    _choice(listing, "--priority", work_orders.PRIORITIES)


@command("work_create")
def _work_create(store: Store, args: argparse.Namespace) -> Any:
    return work_orders.create_work_order(
        store,
        actor=args.actor,
        code=args.code,
        bridge_id=args.bridge_id,
        title=args.title,
        priority=args.priority,
        estimated_cents=parse_cents(args.estimated_cost, "estimated_cost"),
        defect_id=args.defect_id,
        budget_id=args.budget_id,
        planned_start=args.planned_start,
        planned_end=args.planned_end,
    )


@command("work_approve")
def _work_approve(store: Store, args: argparse.Namespace) -> Any:
    return work_orders.approve_work_order(store, actor=args.actor, order_id=args.order_id)


@command("work_assign")
def _work_assign(store: Store, args: argparse.Namespace) -> Any:
    return work_orders.assign_contractor(
        store,
        actor=args.actor,
        order_id=args.order_id,
        contractor_id=args.contractor_id,
        start_on=args.start_on,
    )


@command("work_start")
def _work_start(store: Store, args: argparse.Namespace) -> Any:
    return work_orders.start_work_order(store, actor=args.actor, order_id=args.order_id)


@command("work_complete")
def _work_complete(store: Store, args: argparse.Namespace) -> Any:
    return work_orders.complete_work_order(
        store,
        actor=args.actor,
        order_id=args.order_id,
        actual_cents=parse_cents(args.actual_cost, "actual_cost"),
        completed_on=args.completed_on,
    )


@command("work_cancel")
def _work_cancel(store: Store, args: argparse.Namespace) -> Any:
    return work_orders.cancel_work_order(store, actor=args.actor, order_id=args.order_id)


@command("work_list")
def _work_list(store: Store, args: argparse.Namespace) -> Any:
    return work_orders.list_work_orders(
        store, bridge_id=args.bridge_id, status=args.status, priority=args.priority
    )


def add_closure_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "closure")
    plan = _leaf(group, "plan", "closure_plan")
    _ids(plan, "bridge_id")
    _choice(plan, "--kind", closures.CLOSURE_KINDS, required=True)
    _required(plan, "--starts-on", "--ends-on", "--reason")
    plan.add_argument("--detour", default="")
    for verb, target in (
        ("activate", "active"),
        ("lift", "lifted"),
        ("cancel", "cancelled"),
    ):
        leaf = _leaf(group, verb, f"closure_{verb}")
        _ids(leaf, "closure_id")
        leaf.set_defaults(target_status=target)
    listing = _leaf(group, "list", "closure_list")
    _optional_int(listing, "--bridge-id")
    _choice(listing, "--status", closures.CLOSURE_STATUSES)
    _optional(listing, "--on-date")


@command("closure_plan")
def _closure_plan(store: Store, args: argparse.Namespace) -> Any:
    return closures.plan_closure(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        kind=args.kind,
        starts_on=args.starts_on,
        ends_on=args.ends_on,
        reason=args.reason,
        detour=args.detour,
    )


@command("closure_activate")
@command("closure_lift")
@command("closure_cancel")
def _closure_transition(store: Store, args: argparse.Namespace) -> Any:
    return closures.transition_closure(
        store,
        actor=args.actor,
        closure_id=args.closure_id,
        status=args.target_status,
    )


@command("closure_list")
def _closure_list(store: Store, args: argparse.Namespace) -> Any:
    return closures.list_closures(
        store, bridge_id=args.bridge_id, status=args.status, on_date=args.on_date
    )


def add_budget_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "budget")
    create = _leaf(group, "create", "budget_create")
    _required_int(create, "--fiscal-year")
    _choice(create, "--category", budgets.BUDGET_CATEGORIES, required=True)
    _required(create, "--allocated")
    listing = _leaf(group, "list", "budget_list")
    _optional_int(listing, "--fiscal-year")


@command("budget_create")
def _budget_create(store: Store, args: argparse.Namespace) -> Any:
    return budgets.create_budget(
        store,
        actor=args.actor,
        fiscal_year=args.fiscal_year,
        category=args.category,
        allocated_cents=parse_cents(args.allocated, "allocated"),
    )


@command("budget_list")
def _budget_list(store: Store, args: argparse.Namespace) -> Any:
    return budgets.budget_utilisation(store, fiscal_year=args.fiscal_year)


def add_report_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "report")
    summary = _leaf(group, "summary", "report_summary")
    _required(summary, "--as-of")
    _leaf(group, "condition", "report_condition")
    health = _leaf(group, "health", "report_health")
    _ids(health, "bridge_id")
    audit = _leaf(group, "audit", "report_audit")
    _optional(audit, "--entity")
    _int_default(audit, "--limit", 100)

    data = _group(subparsers, "data")
    _leaf(data, "export", "data_export")
    for leaf_name, command_name, argument in (
        ("import-bridges", "data_import", "path"),
        ("backup", "data_backup", "destination"),
        ("import-structure", "data_import_structure", "path"),
        ("verify-backup", "data_verify_backup", "path"),
    ):
        _optional(_leaf(data, leaf_name, command_name), argument)


@command("report_summary")
def _report_summary(store: Store, args: argparse.Namespace) -> Any:
    return reports.network_summary(store, as_of=args.as_of)


@command("report_condition")
def _report_condition(store: Store, args: argparse.Namespace) -> Any:
    return reports.condition_by_element_kind(store)


@command("report_health")
def _report_health(store: Store, args: argparse.Namespace) -> Any:
    return reports.bridge_health(store, args.bridge_id)


@command("report_audit")
def _report_audit(store: Store, args: argparse.Namespace) -> Any:
    return reports.audit_trail(store, entity=args.entity, limit=args.limit)


@command("data_export")
def _data_export(store: Store, args: argparse.Namespace) -> Any:
    return transfer.export_json(store)


@command("data_import")
def _data_import(store: Store, args: argparse.Namespace) -> Any:
    document = transfer.load_json_file(args.path)
    count = transfer.import_bridges(store, actor=args.actor, document=document)
    return {"imported_bridges": count}


@command("data_backup")
def _data_backup(store: Store, args: argparse.Namespace) -> Any:
    target = transfer.backup_database(store, args.destination)
    return {"backup": str(target)}


@command("data_import_structure")
def _data_import_structure(store: Store, args: argparse.Namespace) -> Any:
    document = transfer.load_json_file(args.path)
    return transfer.import_structure(store, actor=args.actor, document=document)


@command("data_verify_backup")
def _data_verify_backup(store: Store, args: argparse.Namespace) -> Any:
    return transfer.verify_backup(args.path)


def add_permit_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "permit")
    issue = _leaf(group, "issue", "permit_issue")
    _required(issue, "--code", "--vehicle", "--valid-from", "--valid-to")
    _ids(issue, "bridge_id")
    _required_float(issue, "--gross-t", "--axle-t")
    for verb, target in (("use", "used"), ("expire", "expired"), ("revoke", "revoked")):
        leaf = _leaf(group, verb, f"permit_{verb}")
        _ids(leaf, "permit_id")
        leaf.set_defaults(target_status=target)
    listing = _leaf(group, "list", "permit_list")
    _optional_int(listing, "--bridge-id")
    _choice(listing, "--status", permits.PERMIT_STATUSES)


@command("permit_issue")
def _permit_issue(store: Store, args: argparse.Namespace) -> Any:
    return permits.issue_permit(
        store,
        actor=args.actor,
        code=args.code,
        bridge_id=args.bridge_id,
        vehicle=args.vehicle,
        gross_t=args.gross_t,
        axle_t=args.axle_t,
        valid_from=args.valid_from,
        valid_to=args.valid_to,
    )


@command("permit_use")
@command("permit_expire")
@command("permit_revoke")
def _permit_transition(store: Store, args: argparse.Namespace) -> Any:
    return permits.transition_permit(
        store, actor=args.actor, permit_id=args.permit_id, status=args.target_status
    )


@command("permit_list")
def _permit_list(store: Store, args: argparse.Namespace) -> Any:
    return permits.list_permits(store, bridge_id=args.bridge_id, status=args.status)


def add_finding_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "finding")
    record = _leaf(group, "record", "finding_record")
    _ids(record, "inspection_id", "element_id")
    _required_int(record, "--condition")
    record.add_argument("--note", default="")
    amend = _leaf(group, "amend", "finding_amend")
    _ids(amend, "finding_id")
    _required_int(amend, "--condition")
    _required(amend, "--note")
    listing = _leaf(group, "list", "finding_list")
    _ids(listing, "inspection_id")
    worst = _leaf(group, "worst", "finding_worst")
    _int_default(worst, "--limit", 20)


@command("finding_record")
def _finding_record(store: Store, args: argparse.Namespace) -> Any:
    return findings.record_finding(
        store,
        actor=args.actor,
        inspection_id=args.inspection_id,
        element_id=args.element_id,
        condition=args.condition,
        note=args.note,
    )


@command("finding_amend")
def _finding_amend(store: Store, args: argparse.Namespace) -> Any:
    return findings.amend_finding(
        store,
        actor=args.actor,
        finding_id=args.finding_id,
        condition=args.condition,
        note=args.note,
    )


@command("finding_list")
def _finding_list(store: Store, args: argparse.Namespace) -> Any:
    return findings.list_findings(store, args.inspection_id)


@command("finding_worst")
def _finding_worst(store: Store, args: argparse.Namespace) -> Any:
    return findings.worst_elements(store, limit=args.limit)


def add_forecast_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "forecast")
    element = _leaf(group, "element", "forecast_element")
    _ids(element, "element_id")
    _required_int(element, "--years")
    bridge = _leaf(group, "bridge", "forecast_bridge")
    _ids(bridge, "bridge_id")
    _required_int(bridge, "--years")
    severe = _leaf(group, "severe", "forecast_severe")
    _ids(severe, "element_id")
    severe.add_argument("--threshold-pct", type=float, default=10.0)

    programme_group = _group(subparsers, "programme")
    due = _leaf(programme_group, "due", "programme_due")
    _choice(due, "--kind", inspections.INSPECTION_KINDS, required=True)
    _required(due, "--as-of")
    schedule = _leaf(programme_group, "schedule", "programme_schedule")
    _choice(schedule, "--kind", inspections.INSPECTION_KINDS, required=True)
    _required(schedule, "--inspector", "--scheduled-on", "--due-on")


@command("forecast_element")
def _forecast_element(store: Store, args: argparse.Namespace) -> Any:
    return forecast.element_forecast(store, args.element_id, years=args.years)


@command("forecast_bridge")
def _forecast_bridge(store: Store, args: argparse.Namespace) -> Any:
    return forecast.bridge_forecast(store, args.bridge_id, years=args.years)


@command("forecast_severe")
def _forecast_severe(store: Store, args: argparse.Namespace) -> Any:
    return forecast.years_until_severe(store, args.element_id, threshold_pct=args.threshold_pct)


@command("programme_due")
def _programme_due(store: Store, args: argparse.Namespace) -> Any:
    return programme.due_bridges(store, kind=args.kind, as_of=args.as_of)


@command("programme_schedule")
def _programme_schedule(store: Store, args: argparse.Namespace) -> Any:
    return programme.schedule_programme(
        store,
        actor=args.actor,
        kind=args.kind,
        inspector=args.inspector,
        scheduled_on=args.scheduled_on,
        due_on=args.due_on,
    )


def add_priority_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "priority")
    defects_leaf = _leaf(group, "defects", "priority_defects")
    _required(defects_leaf, "--as-of")
    _int_default(defects_leaf, "--limit", 50)
    _leaf(group, "backlog", "priority_backlog")
    work = _leaf(group, "work", "priority_work")
    _required(work, "--as-of")

    quality_group = _group(subparsers, "quality")
    report = _leaf(quality_group, "report", "quality_report")
    _required(report, "--as-of")


@command("priority_defects")
def _priority_defects(store: Store, args: argparse.Namespace) -> Any:
    return prioritisation.ranked_defects(store, as_of=args.as_of, limit=args.limit)


@command("priority_backlog")
def _priority_backlog(store: Store, args: argparse.Namespace) -> Any:
    return prioritisation.backlog_value(store)


@command("priority_work")
def _priority_work(store: Store, args: argparse.Namespace) -> Any:
    return prioritisation.ranked_work(store, as_of=args.as_of)


@command("quality_report")
def _quality_report(store: Store, args: argparse.Namespace) -> Any:
    return quality.quality_report(store, as_of=args.as_of)


def add_csv_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "csv")
    _leaf(group, "bridges", "csv_bridges")
    _leaf(group, "defects", "csv_defects")
    _leaf(group, "work", "csv_work")
    _optional(_leaf(group, "import-bridges", "csv_import"), "path")

    performance_group = _group(subparsers, "performance")
    _leaf(performance_group, "contractors", "performance_contractors")
    _leaf(performance_group, "inspectors", "performance_inspectors")
    history = _leaf(performance_group, "bridge-cost", "performance_bridge_cost")
    _ids(history, "bridge_id")


@command("csv_bridges")
def _csv_bridges(store: Store, args: argparse.Namespace) -> Any:
    return csv_transfer.bridges_to_csv(store).rstrip("\n")


@command("csv_defects")
def _csv_defects(store: Store, args: argparse.Namespace) -> Any:
    return csv_transfer.defects_to_csv(store).rstrip("\n")


@command("csv_work")
def _csv_work(store: Store, args: argparse.Namespace) -> Any:
    return csv_transfer.work_orders_to_csv(store).rstrip("\n")


@command("csv_import")
def _csv_import(store: Store, args: argparse.Namespace) -> Any:
    try:
        text = Path(args.path).read_text(encoding="utf-8")
    except OSError as exc:
        raise EnvironmentError_(f"cannot read {args.path}: {exc}") from exc
    count = csv_transfer.import_bridges_csv(store, actor=args.actor, text=text)
    return {"imported_bridges": count}


@command("performance_contractors")
def _performance_contractors(store: Store, args: argparse.Namespace) -> Any:
    return performance.contractor_performance(store)


@command("performance_inspectors")
def _performance_inspectors(store: Store, args: argparse.Namespace) -> Any:
    return performance.inspector_workload(store)


@command("performance_bridge_cost")
def _performance_bridge_cost(store: Store, args: argparse.Namespace) -> Any:
    return performance.bridge_cost_history(store, args.bridge_id)


def add_portfolio_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "portfolio")
    _leaf(group, "owners", "portfolio_owners")
    _leaf(group, "routes", "portfolio_routes")
    ages = _leaf(group, "ages", "portfolio_ages")
    _required(ages, "--as-of")
    _leaf(group, "materials", "portfolio_materials")
    _int_default(_leaf(group, "oldest", "portfolio_oldest"), "--limit", 10)
    _int_default(_leaf(group, "longest", "portfolio_longest"), "--limit", 10)

    planning_group = _group(subparsers, "planning")
    burn = _leaf(planning_group, "burn", "planning_burn")
    _required_int(burn, "--fiscal-year")
    _required(burn, "--as-of")
    calendar = _leaf(planning_group, "calendar", "planning_calendar")
    _required(calendar, "--starts-on", "--ends-on")
    digest = _leaf(planning_group, "digest", "planning_digest")
    _required(digest, "--as-of")
    _int_default(digest, "--horizon-days", 90)


@command("portfolio_owners")
def _portfolio_owners(store: Store, args: argparse.Namespace) -> Any:
    return portfolio.by_owner(store)


@command("portfolio_routes")
def _portfolio_routes(store: Store, args: argparse.Namespace) -> Any:
    return portfolio.by_route(store)


@command("portfolio_ages")
def _portfolio_ages(store: Store, args: argparse.Namespace) -> Any:
    return portfolio.age_bands(store, as_of=args.as_of)


@command("portfolio_materials")
def _portfolio_materials(store: Store, args: argparse.Namespace) -> Any:
    return portfolio.by_material(store)


@command("portfolio_oldest")
def _portfolio_oldest(store: Store, args: argparse.Namespace) -> Any:
    return portfolio.oldest_bridges(store, limit=args.limit)


@command("portfolio_longest")
def _portfolio_longest(store: Store, args: argparse.Namespace) -> Any:
    return portfolio.longest_bridges(store, limit=args.limit)


@command("planning_burn")
def _planning_burn(store: Store, args: argparse.Namespace) -> Any:
    return planning.budget_burn(store, fiscal_year=args.fiscal_year, as_of=args.as_of)


@command("planning_calendar")
def _planning_calendar(store: Store, args: argparse.Namespace) -> Any:
    return planning.closure_calendar(store, starts_on=args.starts_on, ends_on=args.ends_on)


@command("planning_digest")
def _planning_digest(store: Store, args: argparse.Namespace) -> Any:
    return planning.due_digest(store, as_of=args.as_of, horizon_days=args.horizon_days)
