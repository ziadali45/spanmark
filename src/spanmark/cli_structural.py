"""CLI commands for structural component registers.

Barriers, stay cables, and fatigue details guard the structure
itself rather than the deck surface, so their command groups live
apart from the deck registers in cli_registers. Each group is a
thin parse-and-delegate surface over its domain module.
"""

from __future__ import annotations

from spanmark import barriers, cables, fatigue, registers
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


def add_cable_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "cable")
    add = _leaf(group, "add", "cable_add")
    _ids(add, "bridge_id")
    _required(add, "--code", "--anchor-location", "--installed-on")
    _choice(add, "--plane", cables.CABLE_PLANES, required=True)
    _required_int(add, "--strand-count", "--condition")
    _required_float(add, "--design-tension-kn")
    reading = _leaf(group, "reading", "cable_reading")
    _ids(reading, "cable_id")
    _required(reading, "--measured-on", "--measured-by")
    _required_float(reading, "--tension-kn")
    _required_int(reading, "--broken-wires")
    listing = _leaf(group, "list", "cable_list")
    _ids(listing, "bridge_id")
    assess = _leaf(group, "assess", "cable_assess")
    _ids(assess, "cable_id")
    _leaf(group, "attention", "cable_attention")
    fan = _leaf(group, "fan", "cable_fan")
    _ids(fan, "bridge_id")
    _status_leaf(group, "cable_status", "cable_id", registers.COMPONENT_STATUSES)


forward(
    "cable_add",
    cables.register_cable,
    "actor",
    "bridge_id",
    "code",
    "plane",
    "anchor_location",
    "strand_count",
    "design_tension_kn",
    "installed_on",
    "condition",
)
forward(
    "cable_reading",
    cables.record_tension,
    "actor",
    "cable_id",
    "measured_on",
    "tension_kn",
    "broken_wires",
    "measured_by",
)
forward("cable_list", cables.list_cables, ".bridge_id")
forward("cable_assess", cables.cable_assessment, ".cable_id")
forward("cable_attention", cables.cable_attention)
forward("cable_fan", cables.fan_summary, ".bridge_id")
forward("cable_status", cables.transition_cable, "actor", "cable_id", "status")


def add_fatigue_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "fatigue")
    add = _leaf(group, "add", "fatigue_add")
    _ids(add, "bridge_id")
    _required(add, "--code", "--location", "--installed-on")
    _choice(add, "--category", tuple(fatigue.DETAIL_CATEGORIES), required=True)
    _required_float(add, "--stress-range-mpa", "--critical-crack-mm")
    _required_int(add, "--cycles-per-year", "--condition")
    reading = _leaf(group, "reading", "fatigue_reading")
    _ids(reading, "detail_id")
    _required(reading, "--measured-on", "--measured-by")
    _required_float(reading, "--crack-length-mm")
    listing = _leaf(group, "list", "fatigue_list")
    _ids(listing, "bridge_id")
    assess = _leaf(group, "assess", "fatigue_assess")
    _ids(assess, "detail_id")
    _required(assess, "--as-of")
    attention = _leaf(group, "attention", "fatigue_attention")
    _required(attention, "--as-of")
    _status_leaf(group, "fatigue_status", "detail_id", registers.COMPONENT_STATUSES)


forward(
    "fatigue_add",
    fatigue.register_detail,
    "actor",
    "bridge_id",
    "code",
    "location",
    "stress_range_mpa",
    "cycles_per_year",
    "critical_crack_mm",
    "installed_on",
    "condition",
    detail_category="category",
)
forward(
    "fatigue_reading",
    fatigue.record_crack,
    "actor",
    "detail_id",
    "measured_on",
    "crack_length_mm",
    "measured_by",
)
forward("fatigue_list", fatigue.list_details, ".bridge_id")
forward("fatigue_assess", fatigue.detail_assessment, ".detail_id", "as_of")
forward("fatigue_attention", fatigue.fatigue_attention, "as_of")
forward("fatigue_status", fatigue.transition_detail, "actor", "detail_id", "status")
