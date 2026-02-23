"""CLI commands for reporting, data transfer, and portfolio views.

These groups read across the whole register rather than operating
one asset class, so they live apart from the operational command
groups in cli_ops. Registration happens on import.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from spanmark import allocation, csv_transfer, performance, planning, portfolio, reports, transfer
from spanmark.cli import (
    Subparsers,
    _group,
    _ids,
    _int_default,
    _leaf,
    _optional,
    _optional_int,
    _required,
    _required_int,
    command,
    delegate,
    forward,
)
from spanmark.errors import EnvironmentError_
from spanmark.store import Store
from spanmark.validation import parse_cents, verdict_result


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


forward("report_summary", reports.network_summary, "as_of")
forward("report_condition", reports.condition_by_element_kind)
forward("report_health", reports.bridge_health, ".bridge_id")
forward("report_audit", reports.audit_trail, "entity", "limit")
forward("data_export", transfer.export_json)


@command("data_import")
def _data_import(store: Store, args: argparse.Namespace) -> Any:
    document = transfer.load_json_file(args.path)
    count = transfer.import_bridges(store, actor=args.actor, document=document)
    return verdict_result(ok_state="bridges_imported", imported_bridges=count)


@command("data_backup")
def _data_backup(store: Store, args: argparse.Namespace) -> Any:
    target = transfer.backup_database(store, args.destination)
    return verdict_result(ok_state="backup_written", backup=str(target))


@command("data_import_structure")
def _data_import_structure(store: Store, args: argparse.Namespace) -> Any:
    document = transfer.load_json_file(args.path)
    return transfer.import_structure(store, actor=args.actor, document=document)


delegate("data_verify_backup", lambda store, args: transfer.verify_backup(args.path))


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


delegate("csv_bridges", lambda store, args: csv_transfer.bridges_to_csv(store).rstrip("\n"))
delegate("csv_defects", lambda store, args: csv_transfer.defects_to_csv(store).rstrip("\n"))
delegate("csv_work", lambda store, args: csv_transfer.work_orders_to_csv(store).rstrip("\n"))


@command("csv_import")
def _csv_import(store: Store, args: argparse.Namespace) -> Any:
    try:
        text = Path(args.path).read_text(encoding="utf-8")
    except OSError as exc:
        raise EnvironmentError_(f"cannot read {args.path}: {exc}") from exc
    count = csv_transfer.import_bridges_csv(store, actor=args.actor, text=text)
    return verdict_result(ok_state="bridges_imported", imported_bridges=count)


forward("performance_contractors", performance.contractor_performance)
forward("performance_inspectors", performance.inspector_workload)
forward("performance_bridge_cost", performance.bridge_cost_history, ".bridge_id")


def add_portfolio_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "portfolio")
    _leaf(group, "owners", "portfolio_owners")
    _leaf(group, "routes", "portfolio_routes")
    ages = _leaf(group, "ages", "portfolio_ages")
    _required(ages, "--as-of")
    _leaf(group, "materials", "portfolio_materials")
    _int_default(_leaf(group, "oldest", "portfolio_oldest"), "--limit", 10)
    _int_default(_leaf(group, "longest", "portfolio_longest"), "--limit", 10)
    wave = _leaf(group, "wave", "portfolio_wave")
    _required(wave, "--as-of")
    _int_default(wave, "--horizon-years", 30)
    _leaf(group, "deck-area", "portfolio_deck_area")

    planning_group = _group(subparsers, "planning")
    burn = _leaf(planning_group, "burn", "planning_burn")
    _required_int(burn, "--fiscal-year")
    _required(burn, "--as-of")
    calendar = _leaf(planning_group, "calendar", "planning_calendar")
    _required(calendar, "--starts-on", "--ends-on")
    digest = _leaf(planning_group, "digest", "planning_digest")
    _required(digest, "--as-of")
    _int_default(digest, "--horizon-days", 90)
    allocate = _leaf(planning_group, "allocate", "planning_allocate")
    _required(allocate, "--budget")
    _optional_int(allocate, "--bridge-id")


forward("portfolio_owners", portfolio.by_owner)
forward("portfolio_routes", portfolio.by_route)
forward("portfolio_ages", portfolio.age_bands, "as_of")
forward("portfolio_materials", portfolio.by_material)
forward("portfolio_oldest", portfolio.oldest_bridges, "limit")
forward("portfolio_longest", portfolio.longest_bridges, "limit")
forward("portfolio_wave", portfolio.replacement_wave, "as_of", "horizon_years")
forward("portfolio_deck_area", portfolio.deck_area_by_status)
forward("planning_burn", planning.budget_burn, "fiscal_year", "as_of")
forward("planning_calendar", planning.closure_calendar, "starts_on", "ends_on")
forward("planning_digest", planning.due_digest, "as_of", "horizon_days")
delegate(
    "planning_allocate",
    lambda store, args: allocation.allocate_budget(
        store,
        budget_cents=parse_cents(args.budget, "budget"),
        bridge_id=args.bridge_id,
    ),
)
