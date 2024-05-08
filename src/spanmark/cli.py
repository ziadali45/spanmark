"""Thin CLI: parse, call one domain function, format the answer.

Renderers format only; every derivation lives in the domain modules.
Exit codes: 0 answered, 1 negative/partial answer, 2 unusable input.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable
from typing import Any, TypeAlias

from spanmark import __version__, bridges, contractors, observability, structure
from spanmark.errors import SpanError
from spanmark.store import Store

Handler = Callable[[Store, argparse.Namespace], Any]
Subparsers: TypeAlias = "argparse._SubParsersAction[argparse.ArgumentParser]"
HANDLERS: dict[str, Handler] = {}


def command(name: str) -> Callable[[Handler], Handler]:
    def register(handler: Handler) -> Handler:
        HANDLERS[name] = handler
        return handler

    return register


def render(result: Any, *, as_json: bool) -> str:
    if as_json:
        return json.dumps(result, indent=2, sort_keys=True, default=str)
    if isinstance(result, list):
        if not result:
            return "(none)"
        return "\n".join(
            "  ".join(f"{key}={value}" for key, value in row.items())
            if isinstance(row, dict)
            else str(row)
            for row in result
        )
    if isinstance(result, dict):
        return "\n".join(f"{key}: {value}" for key, value in result.items())
    return str(result)


def _group(subparsers: Subparsers, name: str) -> Subparsers:
    parser = subparsers.add_parser(name)
    return parser.add_subparsers(dest="action", required=True)


def _leaf(group: Subparsers, name: str, command_name: str) -> argparse.ArgumentParser:
    parser = group.add_parser(name)
    parser.set_defaults(command=command_name)
    return parser


# Argument declaration helpers: every command group declares the same
# shapes (positional ids, required text/number options, choices), so
# the shapes live here once and groups state only their field names.
def _ids(parser: argparse.ArgumentParser, *names: str) -> None:
    for name in names:
        parser.add_argument(name, type=int)


def _required(parser: argparse.ArgumentParser, *names: str) -> None:
    for name in names:
        parser.add_argument(name, required=True)


def _required_int(parser: argparse.ArgumentParser, *names: str) -> None:
    for name in names:
        parser.add_argument(name, type=int, required=True)


def _required_float(parser: argparse.ArgumentParser, *names: str) -> None:
    for name in names:
        parser.add_argument(name, type=float, required=True)


def _optional_int(parser: argparse.ArgumentParser, *names: str) -> None:
    for name in names:
        parser.add_argument(name, type=int)


def _optional_float(parser: argparse.ArgumentParser, *names: str) -> None:
    for name in names:
        parser.add_argument(name, type=float)


def _optional(parser: argparse.ArgumentParser, *names: str) -> None:
    for name in names:
        parser.add_argument(name)


def _int_default(parser: argparse.ArgumentParser, name: str, default: int) -> None:
    parser.add_argument(name, type=int, default=default)


def _choice(
    parser: argparse.ArgumentParser,
    name: str,
    choices: tuple[str, ...],
    *,
    required: bool = False,
) -> None:
    if name.startswith("-"):
        parser.add_argument(name, choices=choices, required=required)
    else:
        parser.add_argument(name, choices=choices)


def _add_bridge_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "bridge")
    add = _leaf(group, "add", "bridge_add")
    _required(add, "--code", "--name", "--route", "--crossing", "--owner")
    _required_int(add, "--year-built", "--lanes")
    _required_float(add, "--length-m", "--width-m")
    listing = _leaf(group, "list", "bridge_list")
    _optional(listing, "--status", "--search")
    show = _leaf(group, "show", "bridge_show")
    _ids(show, "bridge_id")
    status = _leaf(group, "status", "bridge_status")
    _ids(status, "bridge_id")
    _choice(status, "status", bridges.BRIDGE_STATUSES)


@command("bridge_add")
def _bridge_add(store: Store, args: argparse.Namespace) -> Any:
    return bridges.create_bridge(
        store,
        actor=args.actor,
        code=args.code,
        name=args.name,
        route=args.route,
        crossing=args.crossing,
        year_built=args.year_built,
        length_m=args.length_m,
        width_m=args.width_m,
        lanes=args.lanes,
        owner=args.owner,
    )


@command("bridge_list")
def _bridge_list(store: Store, args: argparse.Namespace) -> Any:
    return bridges.list_bridges(store, status=args.status, search=args.search)


@command("bridge_show")
def _bridge_show(store: Store, args: argparse.Namespace) -> Any:
    return bridges.get_bridge(store, args.bridge_id)


@command("bridge_status")
def _bridge_status(store: Store, args: argparse.Namespace) -> Any:
    return bridges.set_bridge_status(
        store, actor=args.actor, bridge_id=args.bridge_id, status=args.status
    )


def _add_structure_commands(subparsers: Subparsers) -> None:
    span = _group(subparsers, "span")
    add = _leaf(span, "add", "span_add")
    _ids(add, "bridge_id")
    _required_int(add, "--number")
    _required_float(add, "--length-m", "--clearance-m")
    _choice(add, "--structure-type", structure.STRUCTURE_TYPES, required=True)
    _choice(add, "--material", structure.MATERIALS, required=True)
    listing = _leaf(span, "list", "span_list")
    _ids(listing, "bridge_id")

    element = _group(subparsers, "element")
    eadd = _leaf(element, "add", "element_add")
    _ids(eadd, "span_id")
    _choice(eadd, "--kind", structure.ELEMENT_KINDS, required=True)
    _required_float(eadd, "--quantity", "--cs1", "--cs2", "--cs3", "--cs4")
    _choice(eadd, "--unit", structure.ELEMENT_UNITS, required=True)
    cond = _leaf(element, "condition", "element_condition")
    _ids(cond, "element_id")
    _required_float(cond, "--cs1", "--cs2", "--cs3", "--cs4")
    elist = _leaf(element, "list", "element_list")
    _ids(elist, "bridge_id")


@command("span_add")
def _span_add(store: Store, args: argparse.Namespace) -> Any:
    return structure.add_span(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        number=args.number,
        length_m=args.length_m,
        structure_type=args.structure_type,
        material=args.material,
        clearance_m=args.clearance_m,
    )


@command("span_list")
def _span_list(store: Store, args: argparse.Namespace) -> Any:
    return structure.list_spans(store, args.bridge_id)


@command("element_add")
def _element_add(store: Store, args: argparse.Namespace) -> Any:
    return structure.add_element(
        store,
        actor=args.actor,
        span_id=args.span_id,
        kind=args.kind,
        quantity=args.quantity,
        unit=args.unit,
        cs1=args.cs1,
        cs2=args.cs2,
        cs3=args.cs3,
        cs4=args.cs4,
    )


@command("element_condition")
def _element_condition(store: Store, args: argparse.Namespace) -> Any:
    return structure.update_element_condition(
        store,
        actor=args.actor,
        element_id=args.element_id,
        cs1=args.cs1,
        cs2=args.cs2,
        cs3=args.cs3,
        cs4=args.cs4,
    )


@command("element_list")
def _element_list(store: Store, args: argparse.Namespace) -> Any:
    return structure.list_elements(store, args.bridge_id)


def _add_contractor_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "contractor")
    add = _leaf(group, "add", "contractor_add")
    _required(add, "--code", "--name", "--licence", "--insurance-expiry")
    listing = _leaf(group, "list", "contractor_list")
    listing.add_argument("--active-only", action="store_true")
    for verb in ("activate", "deactivate"):
        leaf = _leaf(group, verb, f"contractor_{verb}")
        _ids(leaf, "contractor_id")


@command("contractor_add")
def _contractor_add(store: Store, args: argparse.Namespace) -> Any:
    return contractors.create_contractor(
        store,
        actor=args.actor,
        code=args.code,
        name=args.name,
        licence=args.licence,
        insurance_expiry=args.insurance_expiry,
    )


@command("contractor_list")
def _contractor_list(store: Store, args: argparse.Namespace) -> Any:
    return contractors.list_contractors(store, active_only=args.active_only)


@command("contractor_activate")
def _contractor_activate(store: Store, args: argparse.Namespace) -> Any:
    return contractors.set_contractor_active(
        store, actor=args.actor, contractor_id=args.contractor_id, active=True
    )


@command("contractor_deactivate")
def _contractor_deactivate(store: Store, args: argparse.Namespace) -> Any:
    return contractors.set_contractor_active(
        store, actor=args.actor, contractor_id=args.contractor_id, active=False
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spanmark",
        description="Bridge inspection and maintenance operations",
    )
    parser.add_argument(
        "--db",
        default=os.environ.get("SPANMARK_DB", "spanmark.db"),
        help="database path (default: $SPANMARK_DB or spanmark.db)",
    )
    parser.add_argument("--actor", default="", help="who is performing the action")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument("--version", action="version", version=f"spanmark {__version__}")
    subparsers = parser.add_subparsers(dest="group", required=True)
    _add_bridge_commands(subparsers)
    _add_structure_commands(subparsers)
    _add_contractor_commands(subparsers)
    cli_ops.add_inspection_commands(subparsers)
    cli_ops.add_defect_commands(subparsers)
    cli_ops.add_rating_commands(subparsers)
    cli_ops.add_work_commands(subparsers)
    cli_ops.add_closure_commands(subparsers)
    cli_ops.add_budget_commands(subparsers)
    cli_ops.add_report_commands(subparsers)
    cli_ops.add_permit_commands(subparsers)
    cli_ops.add_finding_commands(subparsers)
    cli_ops.add_forecast_commands(subparsers)
    cli_ops.add_priority_commands(subparsers)
    cli_ops.add_csv_commands(subparsers)
    cli_ops.add_portfolio_commands(subparsers)
    cli_views.add_crew_commands(subparsers)
    cli_views.add_document_commands(subparsers)
    cli_views.add_traffic_commands(subparsers)
    cli_views.add_risk_commands(subparsers)
    cli_views.add_material_commands(subparsers)
    cli_views.add_analytics_commands(subparsers)
    cli_views.add_demo_commands(subparsers)
    cli_views.add_system_commands(subparsers)
    cli_views.add_notification_commands(subparsers)
    cli_views.add_scheduling_commands(subparsers)
    cli_views.add_comparison_commands(subparsers)
    cli_views.add_cost_commands(subparsers)
    cli_views.add_history_commands(subparsers)
    cli_views.add_outlook_commands(subparsers)
    cli_registers.add_joint_commands(subparsers)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    logger = observability.configure_logging()
    command_name = str(args.command)
    store = None
    try:
        store = Store(args.db)
        result = HANDLERS[command_name](store, args)
    except SpanError as exc:
        observability.record_command(command_name, "error")
        logger.warning("command_failed", command=command_name, error=exc.code)
        if args.json:
            print(json.dumps(exc.as_dict(), sort_keys=True), file=sys.stderr)
        else:
            print(f"error [{exc.code}]: {exc.message}", file=sys.stderr)
        return exc.exit_code
    finally:
        if store is not None:
            store.close()
    observability.record_command(command_name, "ok")
    print(render(result, as_json=args.json))
    return 0


# Imported last: command modules register their handlers against the
# registry defined above, so they can only load once it exists.
from spanmark import cli_ops, cli_registers, cli_views  # noqa: E402
