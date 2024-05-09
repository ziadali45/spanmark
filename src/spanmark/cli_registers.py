"""CLI commands for component registers (joints, bearings, coatings).

Each register group is a thin parse-and-delegate surface over its
domain module; derivations stay in the domain layer.
"""

from __future__ import annotations

from spanmark import joints
from spanmark.cli import (
    Subparsers,
    _choice,
    _group,
    _ids,
    _leaf,
    _required,
    _required_float,
    _required_int,
    delegate,
)


def add_joint_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "joint")
    add = _leaf(group, "add", "joint_add")
    _ids(add, "bridge_id")
    _required(add, "--code", "--location", "--installed-on")
    _choice(add, "--type", joints.JOINT_TYPES, required=True)
    _required_float(add, "--capacity-mm")
    _required_int(add, "--condition")
    reading = _leaf(group, "reading", "joint_reading")
    _ids(reading, "joint_id")
    _required(reading, "--measured-on", "--measured-by")
    _required_float(reading, "--gap-mm", "--temperature-c")
    listing = _leaf(group, "list", "joint_list")
    _ids(listing, "bridge_id")
    assess = _leaf(group, "assess", "joint_assess")
    _ids(assess, "joint_id")
    _required(assess, "--as-of")
    attention = _leaf(group, "attention", "joint_attention")
    _required(attention, "--as-of")


delegate(
    "joint_add",
    lambda store, args: joints.register_joint(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        code=args.code,
        location=args.location,
        joint_type=args.type,
        movement_capacity_mm=args.capacity_mm,
        installed_on=args.installed_on,
        condition=args.condition,
    ),
)
delegate(
    "joint_reading",
    lambda store, args: joints.record_reading(
        store,
        actor=args.actor,
        joint_id=args.joint_id,
        measured_on=args.measured_on,
        gap_mm=args.gap_mm,
        temperature_c=args.temperature_c,
        measured_by=args.measured_by,
    ),
)
delegate("joint_list", lambda store, args: joints.list_joints(store, args.bridge_id))
delegate(
    "joint_assess",
    lambda store, args: joints.joint_assessment(store, args.joint_id, as_of=args.as_of),
)
delegate(
    "joint_attention",
    lambda store, args: joints.joints_needing_attention(store, as_of=args.as_of),
)
