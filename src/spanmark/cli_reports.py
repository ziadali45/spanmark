"""CLI commands for reporting, data transfer, and portfolio views.

These groups read across the whole register rather than operating
one asset class, so they live apart from the operational command
groups in cli_ops. Registration happens on import.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from spanmark import csv_transfer, performance, reports, transfer
from spanmark.cli import (
    Subparsers,
    _group,
    _ids,
    _int_default,
    _leaf,
    _optional,
    _required,
    command,
    delegate,
    forward,
)
from spanmark.errors import EnvironmentError_
from spanmark.store import Store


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
    return {"imported_bridges": count}


@command("data_backup")
def _data_backup(store: Store, args: argparse.Namespace) -> Any:
    target = transfer.backup_database(store, args.destination)
    return {"backup": str(target)}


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
    return {"imported_bridges": count}


forward("performance_contractors", performance.contractor_performance)
forward("performance_inspectors", performance.inspector_workload)
forward("performance_bridge_cost", performance.bridge_cost_history, ".bridge_id")
