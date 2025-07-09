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
    _reading_leaf,
    _required,
    _required_float,
    _required_int,
    _tail_leaves,
    forward,
    forward_register_add,
    forward_register_reading,
    forward_register_tail,
)
from spanmark.cli_registers import _dated_register_group, _forward_dated_register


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
forward_register_tail(
    "barrier",
    "barrier_id",
    barriers.list_barriers,
    barriers.barrier_assessment,
    barriers.barrier_attention,
    barriers.transition_barrier,
)


def add_cable_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "cable")
    add = _add_leaf(group, "cable_add", place="--anchor-location")
    _choice(add, "--plane", cables.CABLE_PLANES, required=True)
    _required_int(add, "--strand-count")
    _required_float(add, "--design-tension-kn")
    reading = _reading_leaf(group, "cable_reading", "cable_id")
    _required_float(reading, "--tension-kn")
    _required_int(reading, "--broken-wires")
    _tail_leaves(group, "cable", "cable_id")
    fan = _leaf(group, "fan", "cable_fan")
    _ids(fan, "bridge_id")


forward_register_add("cable_add", cables.register_cable)
forward_register_reading("cable_reading", cables.record_tension)
forward("cable_fan", cables.fan_summary, ".bridge_id")
forward_register_tail(
    "cable",
    "cable_id",
    cables.list_cables,
    cables.cable_assessment,
    cables.cable_attention,
    cables.transition_cable,
)


def add_fatigue_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="fatigue",
        prefix="fatigue",
        id_name="detail_id",
        choice_flag="--category",
        choice_values=tuple(fatigue.DETAIL_CATEGORIES),
        add_floats=("--stress-range-mpa", "--critical-crack-mm"),
        add_ints=("--cycles-per-year",),
        reading_floats=("--crack-length-mm",),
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
    _dated_register_group(
        subparsers,
        group_name="seismic",
        prefix="seismic",
        id_name="device_id",
        choice_flag="--type",
        choice_values=seismic.DEVICE_TYPES,
        add_floats=("--design-displacement-mm", "--force-capacity-kn", "--gap-mm"),
        add_ints=(),
        reading_floats=("--displacement-mm", "--force-kn"),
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
    _dated_register_group(
        subparsers,
        group_name="tendon",
        prefix="tendon",
        id_name="tendon_id",
        choice_flag="--duct-type",
        choice_values=tendons.DUCT_TYPES,
        add_floats=(
            "--strand-area-mm2",
            "--ultimate-strength-mpa",
            "--jacking-force-kn",
            "--length-m",
        ),
        add_ints=("--strand-count",),
        reading_floats=("--lift-off-force-kn", "--grout-void-pct"),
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
    _dated_register_group(
        subparsers,
        group_name="settlement",
        prefix="settlement",
        id_name="point_id",
        choice_flag="--support-type",
        choice_values=settlement.SUPPORT_TYPES,
        add_floats=(
            "--baseline-elevation-m",
            "--allowable-settlement-mm",
            "--span-to-adjacent-m",
        ),
        add_ints=(),
        reading_floats=("--elevation-m", "--tilt-mm-per-m"),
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
    _dated_register_group(
        subparsers,
        group_name="fender",
        prefix="fender",
        id_name="fender_id",
        choice_flag="--type",
        choice_values=fenders.FENDER_TYPES,
        add_floats=(
            "--rated-energy-kj",
            "--rated-reaction-kn",
            "--rated-deflection-mm",
            "--design-vessel-tonnes",
        ),
        add_ints=(),
        reading_floats=("--deflection-mm", "--permanent-set-mm", "--panel-damage-pct"),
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
    _dated_register_group(
        subparsers,
        group_name="anchor",
        prefix="anchor",
        id_name="anchor_id",
        choice_flag="--type",
        choice_values=anchors.ANCHOR_TYPES,
        add_floats=(
            "--design-load-kn",
            "--lock-off-load-kn",
            "--free-length-m",
            "--bonded-length-m",
        ),
        add_ints=(),
        reading_floats=("--lift-off-load-kn", "--head-displacement-mm", "--corrosion-pct"),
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
