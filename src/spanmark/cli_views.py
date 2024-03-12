"""CLI commands for crews, documents, and later register views.

Kept apart from cli_ops so each command module stays reviewable;
registration happens on import from cli.build_parser's module load.
"""

from __future__ import annotations

import argparse
from typing import Any

from spanmark import crews, documents
from spanmark.cli import _group, _leaf, command
from spanmark.store import Store


def add_crew_commands(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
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
    book.add_argument("--starts-on", required=True)
    book.add_argument("--ends-on", required=True)
    for verb, target in (("done", "done"), ("cancel", "cancelled")):
        leaf = _leaf(group, verb, f"crew_{verb}")
        leaf.add_argument("booking_id", type=int)
        leaf.set_defaults(target_status=target)
    schedule = _leaf(group, "schedule", "crew_schedule")
    schedule.add_argument("crew_id", type=int)
    schedule.add_argument("--starts-on", required=True)
    schedule.add_argument("--ends-on", required=True)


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


def add_document_commands(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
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
    expiring.add_argument("--as-of", required=True)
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
