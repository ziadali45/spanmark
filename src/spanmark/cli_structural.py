"""CLI commands for structural component registers.

Barriers, stay cables, and fatigue details guard the structure
itself rather than the deck surface, so their command groups live
apart from the deck registers in cli_registers. Each group is a
thin parse-and-delegate surface over its domain module.
"""

from __future__ import annotations

from spanmark import barriers, registers
from spanmark.cli import (
    Subparsers,
    _choice,
    _group,
    _ids,
    _leaf,
    _required,
    _required_float,
    _required_int,
    _status_leaf,
    forward,
)


def add_barrier_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "barrier")
    add = _leaf(group, "add", "barrier_add")
    _ids(add, "bridge_id")
    _required(add, "--code", "--installed-on")
    _choice(add, "--side", barriers.SIDES, required=True)
    _choice(add, "--type", barriers.BARRIER_TYPES, required=True)
    _choice(add, "--containment", barriers.CONTAINMENT, required=True)
    _required_float(add, "--length-m", "--height-m")
    _required_int(add, "--condition")
    impact = _leaf(group, "impact", "barrier_impact")
    _ids(impact, "barrier_id")
    _required(impact, "--struck-on", "--reported-by")
    _required_float(impact, "--damaged-length-m")
    repair = _leaf(group, "repair", "barrier_repair")
    _ids(repair, "impact_id")
    _required(repair, "--repaired-on")
    listing = _leaf(group, "list", "barrier_list")
    _ids(listing, "bridge_id")
    assess = _leaf(group, "assess", "barrier_assess")
    _ids(assess, "barrier_id")
    _leaf(group, "attention", "barrier_attention")
    _status_leaf(group, "barrier_status", "barrier_id", registers.COMPONENT_STATUSES)


forward(
    "barrier_add",
    barriers.register_barrier,
    "actor",
    "bridge_id",
    "code",
    "side",
    "containment",
    "length_m",
    "height_m",
    "installed_on",
    "condition",
    barrier_type="type",
)
forward(
    "barrier_impact",
    barriers.record_impact,
    "actor",
    "barrier_id",
    "struck_on",
    "damaged_length_m",
    "reported_by",
)
forward("barrier_repair", barriers.repair_impact, "actor", "impact_id", "repaired_on")
forward("barrier_list", barriers.list_barriers, ".bridge_id")
forward("barrier_assess", barriers.barrier_assessment, ".barrier_id")
forward("barrier_attention", barriers.barrier_attention)
forward("barrier_status", barriers.transition_barrier, "actor", "barrier_id", "status")
