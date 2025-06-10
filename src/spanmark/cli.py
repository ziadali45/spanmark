"""Thin CLI: parse, call one domain function, format the answer.

Renderers format only; every derivation lives in the domain modules.
Exit codes: 0 answered, 1 negative/partial answer, 2 unusable input.
"""

from __future__ import annotations

import argparse
import inspect
import json
import os
import sys
from collections.abc import Callable
from typing import Any, TypeAlias

from spanmark import __version__, bridges, contractors, observability, registers, structure
from spanmark.errors import SpanError
from spanmark.store import Store
from spanmark.validation import parse_cents

Handler = Callable[[Store, argparse.Namespace], Any]
Subparsers: TypeAlias = "argparse._SubParsersAction[argparse.ArgumentParser]"
HANDLERS: dict[str, Handler] = {}


def command(name: str) -> Callable[[Handler], Handler]:
    def register(handler: Handler) -> Handler:
        HANDLERS[name] = handler
        return handler

    return register


def delegate(name: str, handler: Handler) -> None:
    """Register a one-call delegation to a domain function.

    Most commands are a single domain call with parsed arguments;
    naming a wrapper function for each only repeats the registry
    entry. Handlers with real logic still use @command.
    """
    HANDLERS[name] = handler


def forward(
    name: str,
    function: Callable[..., Any],
    *fields: str,
    cents: dict[str, str] | None = None,
    **renames: str,
) -> None:
    """Register a command that forwards parsed arguments by name.

    Each field is passed as a keyword argument of the same name; a
    leading dot passes it positionally (``".bridge_id"``), and a
    rename maps a domain parameter to a differently named flag
    (``joint_type="type"``). Money flags arrive as decimal text
    and the domain speaks integer cents, so ``cents`` maps a
    cents parameter to its flag and the conversion happens here
    once instead of in a delegate lambda per command.
    """

    def handler(store: Store, args: argparse.Namespace) -> Any:
        positional = [getattr(args, field[1:]) for field in fields if field.startswith(".")]
        keywords = {field: getattr(args, field) for field in fields if not field.startswith(".")}
        keywords.update({dest: getattr(args, source) for dest, source in renames.items()})
        for dest, source in (cents or {}).items():
            keywords[dest] = parse_cents(getattr(args, source), source)
        return function(store, *positional, **keywords)

    HANDLERS[name] = handler


def _signature_fields(function: Callable[..., Any], supplied: set[str]) -> tuple[str, ...]:
    """Domain parameters forwarded by name, minus store and supplied ones.

    A register function's signature already states every field its
    command collects; restating that list at each forward site only
    lets the two drift. Parameters whose flag is named differently
    arrive through renames or cents and are supplied there instead.
    """
    return tuple(
        parameter
        for parameter in inspect.signature(function).parameters
        if parameter != "store" and parameter not in supplied
    )


def forward_register_add(
    name: str,
    function: Callable[..., Any],
    *,
    cents: dict[str, str] | None = None,
    **renames: str,
) -> None:
    """Forward a component-register add, fields from the signature.

    Every register creation carries actor, bridge, code, a place,
    an installation day, and condition plus its own fields, all
    named in its signature; a group states only the flags whose
    names differ from the domain parameters they feed.
    """
    supplied = set(renames) | set(cents or ())
    forward(name, function, *_signature_fields(function, supplied), cents=cents, **renames)


def forward_register_reading(name: str, function: Callable[..., Any]) -> None:
    """Forward a component reading: actor, component, date, measurer."""
    forward(name, function, *_signature_fields(function, set()))


def forward_register_tail(
    prefix: str,
    id_name: str,
    list_function: Callable[..., Any],
    assess_function: Callable[..., Any],
    attention_function: Callable[..., Any],
    transition_function: Callable[..., Any],
    *,
    as_of: bool = False,
) -> None:
    """Forward the list/assess/attention/status tail of a register.

    Every component register ends with the same four commands over
    its own functions; only the command prefix and the component
    id name differ, so groups state those once. Registers whose
    assessment is dated pass ``as_of`` so both dated commands
    receive the same day the parser collected.
    """
    dated = ("as_of",) if as_of else ()
    forward(f"{prefix}_list", list_function, ".bridge_id")
    forward(f"{prefix}_assess", assess_function, f".{id_name}", *dated)
    forward(f"{prefix}_attention", attention_function, *dated)
    forward(f"{prefix}_status", transition_function, "actor", id_name, "status")


def forward_programme(name: str, function: Callable[..., Any]) -> None:
    """Forward a dated renewal programme: as-of day and horizon."""
    forward(name, function, "as_of", "horizon_years")


def forward_calc(name: str, function: Callable[..., Any], *fields: str) -> None:
    """Register a screening calculation that needs no database.

    The analytical modules judge stated inputs, not stored rows, so
    their commands forward parsed flags only; the store the
    dispatcher opened is deliberately unused, and a calculation can
    never mutate the register it is screening for.
    """

    def handler(store: Store, args: argparse.Namespace) -> Any:
        return function(**{field: getattr(args, field) for field in fields})

    HANDLERS[name] = handler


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


def _status_leaf(group: Subparsers, command: str, id_name: str, statuses: tuple[str, ...]) -> None:
    """Lifecycle status leaf shared by every component register.

    Every register moves through the same CLI shape — component id
    plus a status word from its own status set — so the shape is
    declared once and each group supplies only its names.
    """
    status = _leaf(group, "status", command)
    _ids(status, id_name)
    _choice(status, "status", statuses)


# The remaining register leaves repeat one shape per verb across
# every component group: a reading names its component and who
# measured it, a list is scoped to one bridge, an assessment names
# one component, and attention/programme views are dated. Declaring
# each shape once keeps a flag change from landing in one register
# and missing the others.
def _add_leaf(
    group: Subparsers,
    command: str,
    *,
    place: str | None = "--location",
    dated: str = "--installed-on",
    extra: tuple[str, ...] = (),
) -> argparse.ArgumentParser:
    """Register-add leaf with the flags every component carries.

    A component is added to one bridge under a code, at a place,
    from an installation day, with a condition grade; registers
    that name their place or day differently pass those flags,
    a barrier's place is a side choice declared by its group,
    and extra required text (a renewal cost) rides along here
    so the shared shape is stated once.
    """
    add = _leaf(group, "add", command)
    _ids(add, "bridge_id")
    _required(add, "--code", *([place] if place else []), dated, *extra)
    _required_int(add, "--condition")
    return add


def _reading_leaf(group: Subparsers, command: str, id_name: str) -> argparse.ArgumentParser:
    reading = _leaf(group, "reading", command)
    _ids(reading, id_name)
    _required(reading, "--measured-on", "--measured-by")
    return reading


def _list_leaf(group: Subparsers, command: str) -> None:
    listing = _leaf(group, "list", command)
    _ids(listing, "bridge_id")


def _filtered_list_leaf(group: Subparsers, command: str) -> argparse.ArgumentParser:
    """List leaf filtered optionally to one bridge, for network lists."""
    listing = _leaf(group, "list", command)
    _optional_int(listing, "--bridge-id")
    return listing


def _assess_leaf(group: Subparsers, command: str, id_name: str, *, as_of: bool = False) -> None:
    assess = _leaf(group, "assess", command)
    _ids(assess, id_name)
    if as_of:
        _required(assess, "--as-of")


def _attention_leaf(group: Subparsers, command: str, *, as_of: bool = False) -> None:
    attention = _leaf(group, "attention", command)
    if as_of:
        _required(attention, "--as-of")


def _dated_leaf(group: Subparsers, name: str, command: str) -> argparse.ArgumentParser:
    """A leaf judged as of a stated day."""
    leaf = _leaf(group, name, command)
    _required(leaf, "--as-of")
    return leaf


def _programme_leaf(group: Subparsers, command: str) -> None:
    programme = _dated_leaf(group, "programme", command)
    _int_default(programme, "--horizon-years", 10)


def _tail_leaves(
    group: Subparsers,
    prefix: str,
    id_name: str,
    statuses: tuple[str, ...] = registers.COMPONENT_STATUSES,
    *,
    as_of: bool = False,
    attention: bool = True,
    programme: bool = False,
) -> None:
    """List/assess/attention/programme/status leaves of one register.

    Every component group ends with the same tail commands over
    its own prefix and id name; only the dating, the presence of
    an attention or programme view, and the status set differ,
    so a group states those once instead of repeating five leaf
    declarations that could drift apart.
    """
    _list_leaf(group, f"{prefix}_list")
    _assess_leaf(group, f"{prefix}_assess", id_name, as_of=as_of)
    if attention:
        _attention_leaf(group, f"{prefix}_attention", as_of=as_of)
    if programme:
        _programme_leaf(group, f"{prefix}_programme")
    _status_leaf(group, f"{prefix}_status", id_name, statuses)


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


forward("bridge_add", bridges.create_bridge, "actor", *bridges.BRIDGE_FIELDS)
forward("bridge_list", bridges.list_bridges, "status", "search")
forward("bridge_show", bridges.get_bridge, ".bridge_id")
forward("bridge_status", bridges.set_bridge_status, "actor", "bridge_id", "status")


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


forward(
    "span_add",
    structure.add_span,
    "actor",
    "bridge_id",
    "number",
    "length_m",
    "structure_type",
    "material",
    "clearance_m",
)
forward("span_list", structure.list_spans, ".bridge_id")
forward(
    "element_add",
    structure.add_element,
    "actor",
    "span_id",
    "kind",
    "quantity",
    "unit",
    "cs1",
    "cs2",
    "cs3",
    "cs4",
)
forward(
    "element_condition",
    structure.update_element_condition,
    "actor",
    "element_id",
    "cs1",
    "cs2",
    "cs3",
    "cs4",
)
forward("element_list", structure.list_elements, ".bridge_id")


def _add_contractor_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "contractor")
    add = _leaf(group, "add", "contractor_add")
    _required(add, "--code", "--name", "--licence", "--insurance-expiry")
    listing = _leaf(group, "list", "contractor_list")
    listing.add_argument("--active-only", action="store_true")
    for verb in ("activate", "deactivate"):
        leaf = _leaf(group, verb, f"contractor_{verb}")
        _ids(leaf, "contractor_id")


forward(
    "contractor_add",
    contractors.create_contractor,
    "actor",
    "code",
    "name",
    "licence",
    "insurance_expiry",
)
forward("contractor_list", contractors.list_contractors, "active_only")
delegate(
    "contractor_activate",
    lambda store, args: contractors.set_contractor_active(
        store, actor=args.actor, contractor_id=args.contractor_id, active=True
    ),
)
delegate(
    "contractor_deactivate",
    lambda store, args: contractors.set_contractor_active(
        store, actor=args.actor, contractor_id=args.contractor_id, active=False
    ),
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
    cli_reports.add_report_commands(subparsers)
    cli_ops.add_permit_commands(subparsers)
    cli_ops.add_finding_commands(subparsers)
    cli_ops.add_forecast_commands(subparsers)
    cli_ops.add_priority_commands(subparsers)
    cli_ops.add_opening_commands(subparsers)
    cli_reports.add_csv_commands(subparsers)
    cli_reports.add_portfolio_commands(subparsers)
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
    cli_registers.add_bearing_commands(subparsers)
    cli_registers.add_coating_commands(subparsers)
    cli_registers.add_component_commands(subparsers)
    cli_registers.add_drainage_commands(subparsers)
    cli_registers.add_cathodic_commands(subparsers)
    cli_registers.add_surfacing_commands(subparsers)
    cli_registers.add_sensor_commands(subparsers)
    cli_registers.add_lighting_commands(subparsers)
    cli_registers.add_dehumidification_commands(subparsers)
    cli_registers.add_access_commands(subparsers)
    cli_registers.add_machinery_commands(subparsers)
    cli_registers.add_navmark_commands(subparsers)
    cli_registers.add_tide_commands(subparsers)
    cli_registers.add_pump_commands(subparsers)
    cli_registers.add_generator_commands(subparsers)
    cli_registers.add_wim_commands(subparsers)
    cli_registers.add_signal_commands(subparsers)
    cli_registers.add_barrier_machine_commands(subparsers)
    cli_structural.add_barrier_commands(subparsers)
    cli_structural.add_cable_commands(subparsers)
    cli_structural.add_fatigue_commands(subparsers)
    cli_structural.add_seismic_commands(subparsers)
    cli_structural.add_tendon_commands(subparsers)
    cli_structural.add_settlement_commands(subparsers)
    cli_structural.add_fender_commands(subparsers)
    cli_structural.add_anchor_commands(subparsers)
    cli_calc.add_calc_commands(subparsers)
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
from spanmark import (  # noqa: E402
    cli_calc,
    cli_ops,
    cli_registers,
    cli_reports,
    cli_structural,
    cli_views,
)
