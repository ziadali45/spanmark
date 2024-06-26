"""CLI commands for reporting, data transfer, and portfolio views.

These groups read across the whole register rather than operating
one asset class, so they live apart from the operational command
groups in cli_ops. Registration happens on import.
"""

from __future__ import annotations

import argparse
from typing import Any

from spanmark import reports, transfer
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
