"""CLI commands for structural component registers.

Barriers, stay cables, and fatigue details guard the structure
itself rather than the deck surface, so their command groups live
apart from the deck registers in cli_registers. Each group is a
thin parse-and-delegate surface over its domain module.
"""

from __future__ import annotations

from spanmark import (
    anchors,
    barriers,
    cables,
    fatigue,
    fenders,
    seismic,
    settlement,
    tendons,
)
from spanmark.cli import (
    Subparsers,
    _add_leaf,
    _choice,
    _group,
    _ids,
    _leaf,
    _required,
    _required_float,
    _tail_leaves,
    forward,
    forward_register_add,
)
from spanmark.cli_registers import _forward_dated_register, dated_group


def add_barrier_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "barrier")
    add = _add_leaf(group, "barrier_add", place=None)
    _choice(add, "--side", barriers.SIDES, required=True)
    _choice(add, "--type", barriers.BARRIER_TYPES, required=True)
    _choice(add, "--containment", barriers.CONTAINMENT, required=True)
    _required_float(add, "--length-m", "--height-m")
    impact = _leaf(group, "impact", "barrier_impact")
    _ids(impact, "barrier_id")
    _required(impact, "--struck-on", "--reported-by")
    _required_float(impact, "--damaged-length-m")
    repair = _leaf(group, "repair", "barrier_repair")
    _ids(repair, "impact_id")
    _required(repair, "--repaired-on")
    _tail_leaves(group, "barrier", "barrier_id")


forward_register_add("barrier_add", barriers.register_barrier, barrier_type="type")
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
    group = dated_group(
        subparsers,
        "cable",
        "cable_id",
        "--plane",
        cables.CABLE_PLANES,
        ("--design-tension-kn",),
        ("--strand-count",),
        ("--tension-kn",),
        reading_ints=("--broken-wires",),
        cost_flag=None,
        place="--anchor-location",
        as_of=False,
        programme=False,
    )
    fan = _leaf(group, "fan", "cable_fan")
    _ids(fan, "bridge_id")


_forward_dated_register(
    "cable",
    "cable_id",
    cables.register_cable,
    cables.record_tension,
    cables.list_cables,
    cables.cable_assessment,
    cables.cable_attention,
    cables.transition_cable,
    as_of=False,
)
forward("cable_fan", cables.fan_summary, ".bridge_id")


def add_fatigue_commands(subparsers: Subparsers) -> None:
    dated_group(
        subparsers,
        "fatigue",
        "detail_id",
        "--category",
        tuple(fatigue.DETAIL_CATEGORIES),
        ("--stress-range-mpa", "--critical-crack-mm"),
        ("--cycles-per-year",),
        ("--crack-length-mm",),
        cost_flag=None,
        programme=False,
    )


_forward_dated_register(
    "fatigue",
    "detail_id",
    fatigue.register_detail,
    fatigue.record_crack,
    fatigue.list_details,
    fatigue.detail_assessment,
    fatigue.fatigue_attention,
    fatigue.transition_detail,
    detail_category="category",
)


def add_seismic_commands(subparsers: Subparsers) -> None:
    dated_group(
        subparsers,
        "seismic",
        "device_id",
        "--type",
        seismic.DEVICE_TYPES,
        ("--design-displacement-mm", "--force-capacity-kn", "--gap-mm"),
        (),
        ("--displacement-mm", "--force-kn"),
        cost_flag=None,
        as_of=False,
        programme=False,
    )


_forward_dated_register(
    "seismic",
    "device_id",
    seismic.register_device,
    seismic.record_movement,
    seismic.list_devices,
    seismic.device_assessment,
    seismic.seismic_attention,
    seismic.transition_device,
    as_of=False,
    device_type="type",
)


def add_tendon_commands(subparsers: Subparsers) -> None:
    dated_group(
        subparsers,
        "tendon",
        "tendon_id",
        "--duct-type",
        tendons.DUCT_TYPES,
        ("--strand-area-mm2", "--ultimate-strength-mpa", "--jacking-force-kn", "--length-m"),
        ("--strand-count",),
        ("--lift-off-force-kn", "--grout-void-pct"),
        reading_ints=("--broken-strands",),
        cost_flag=None,
        dated="--grouted-on",
        as_of=False,
        programme=False,
    )


_forward_dated_register(
    "tendon",
    "tendon_id",
    tendons.register_tendon,
    tendons.record_lift_off,
    tendons.list_tendons,
    tendons.tendon_assessment,
    tendons.tendon_attention,
    tendons.transition_tendon,
    as_of=False,
)


def add_settlement_commands(subparsers: Subparsers) -> None:
    dated_group(
        subparsers,
        "settlement",
        "point_id",
        "--support-type",
        settlement.SUPPORT_TYPES,
        ("--baseline-elevation-m", "--allowable-settlement-mm", "--span-to-adjacent-m"),
        (),
        ("--elevation-m", "--tilt-mm-per-m"),
        cost_flag=None,
        place="--support",
        as_of=False,
        programme=False,
    )


_forward_dated_register(
    "settlement",
    "point_id",
    settlement.register_point,
    settlement.record_levelling,
    settlement.list_points,
    settlement.point_assessment,
    settlement.settlement_attention,
    settlement.transition_point,
    as_of=False,
)


def add_fender_commands(subparsers: Subparsers) -> None:
    dated_group(
        subparsers,
        "fender",
        "fender_id",
        "--type",
        fenders.FENDER_TYPES,
        (
            "--rated-energy-kj",
            "--rated-reaction-kn",
            "--rated-deflection-mm",
            "--design-vessel-tonnes",
        ),
        (),
        ("--deflection-mm", "--permanent-set-mm", "--panel-damage-pct"),
        cost_flag=None,
        as_of=False,
        programme=False,
    )


_forward_dated_register(
    "fender",
    "fender_id",
    fenders.register_fender,
    fenders.record_deflection,
    fenders.list_fenders,
    fenders.fender_assessment,
    fenders.fender_attention,
    fenders.transition_fender,
    as_of=False,
    fender_type="type",
)


def add_anchor_commands(subparsers: Subparsers) -> None:
    dated_group(
        subparsers,
        "anchor",
        "anchor_id",
        "--type",
        anchors.ANCHOR_TYPES,
        ("--design-load-kn", "--lock-off-load-kn", "--free-length-m", "--bonded-length-m"),
        (),
        ("--lift-off-load-kn", "--head-displacement-mm", "--corrosion-pct"),
        cost_flag=None,
        as_of=False,
        programme=False,
    )


_forward_dated_register(
    "anchor",
    "anchor_id",
    anchors.register_anchor,
    anchors.record_lift_off,
    anchors.list_anchors,
    anchors.anchor_assessment,
    anchors.anchor_attention,
    anchors.transition_anchor,
    as_of=False,
    anchor_type="type",
)
