"""CLI commands for component registers (joints, bearings, coatings).

Each register group is a thin parse-and-delegate surface over its
domain module; derivations stay in the domain layer.
"""

from __future__ import annotations

from spanmark import bearings, coatings, components, joints
from spanmark.cli import (
    Subparsers,
    _choice,
    _group,
    _ids,
    _int_default,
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


def add_bearing_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "bearing")
    add = _leaf(group, "add", "bearing_add")
    _ids(add, "bridge_id")
    _required(add, "--code", "--location", "--installed-on")
    _choice(add, "--type", bearings.BEARING_TYPES, required=True)
    _required_int(add, "--design-life-years", "--condition")
    _required_float(add, "--vertical-capacity-kn")
    reading = _leaf(group, "reading", "bearing_reading")
    _ids(reading, "bearing_id")
    _required(reading, "--measured-on", "--measured-by")
    _required_float(reading, "--offset-mm", "--rotation-mrad")
    listing = _leaf(group, "list", "bearing_list")
    _ids(listing, "bridge_id")
    assess = _leaf(group, "assess", "bearing_assess")
    _ids(assess, "bearing_id")
    _required(assess, "--as-of")
    programme = _leaf(group, "programme", "bearing_programme")
    _required(programme, "--as-of")
    _int_default(programme, "--horizon-years", 10)


delegate(
    "bearing_add",
    lambda store, args: bearings.register_bearing(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        code=args.code,
        location=args.location,
        bearing_type=args.type,
        installed_on=args.installed_on,
        design_life_years=args.design_life_years,
        vertical_capacity_kn=args.vertical_capacity_kn,
        condition=args.condition,
    ),
)
delegate(
    "bearing_reading",
    lambda store, args: bearings.record_offset(
        store,
        actor=args.actor,
        bearing_id=args.bearing_id,
        measured_on=args.measured_on,
        offset_mm=args.offset_mm,
        rotation_mrad=args.rotation_mrad,
        measured_by=args.measured_by,
    ),
)
delegate("bearing_list", lambda store, args: bearings.list_bearings(store, args.bridge_id))
delegate(
    "bearing_assess",
    lambda store, args: bearings.bearing_assessment(store, args.bearing_id, as_of=args.as_of),
)
delegate(
    "bearing_programme",
    lambda store, args: bearings.replacement_programme(
        store, as_of=args.as_of, horizon_years=args.horizon_years
    ),
)


def add_coating_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "coating")
    add = _leaf(group, "add", "coating_add")
    _ids(add, "bridge_id")
    _required(add, "--code", "--zone", "--applied-on")
    _choice(add, "--system", coatings.COATING_SYSTEMS, required=True)
    _required_int(add, "--expected-life-years", "--dry-film-um", "--condition")
    _required_float(add, "--area-m2")
    reading = _leaf(group, "reading", "coating_reading")
    _ids(reading, "coating_id")
    _required(reading, "--measured-on", "--measured-by")
    _required_float(reading, "--breakdown-pct")
    listing = _leaf(group, "list", "coating_list")
    _ids(listing, "bridge_id")
    assess = _leaf(group, "assess", "coating_assess")
    _ids(assess, "coating_id")
    _required(assess, "--as-of")
    programme = _leaf(group, "programme", "coating_programme")
    _required(programme, "--as-of")
    _int_default(programme, "--horizon-years", 10)


delegate(
    "coating_add",
    lambda store, args: coatings.register_coating(
        store,
        actor=args.actor,
        bridge_id=args.bridge_id,
        code=args.code,
        zone=args.zone,
        system=args.system,
        applied_on=args.applied_on,
        expected_life_years=args.expected_life_years,
        area_m2=args.area_m2,
        dry_film_um=args.dry_film_um,
        condition=args.condition,
    ),
)
delegate(
    "coating_reading",
    lambda store, args: coatings.record_breakdown(
        store,
        actor=args.actor,
        coating_id=args.coating_id,
        measured_on=args.measured_on,
        breakdown_pct=args.breakdown_pct,
        measured_by=args.measured_by,
    ),
)
delegate("coating_list", lambda store, args: coatings.list_coatings(store, args.bridge_id))
delegate(
    "coating_assess",
    lambda store, args: coatings.coating_assessment(store, args.coating_id, as_of=args.as_of),
)
delegate(
    "coating_programme",
    lambda store, args: coatings.recoat_programme(
        store, as_of=args.as_of, horizon_years=args.horizon_years
    ),
)


def add_component_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "component")
    attention = _leaf(group, "attention", "component_attention")
    _required(attention, "--as-of")
    cashflow = _leaf(group, "cashflow", "component_cashflow")
    _required(cashflow, "--as-of")
    _int_default(cashflow, "--horizon-years", 10)


delegate(
    "component_attention",
    lambda store, args: components.component_attention(store, as_of=args.as_of),
)
delegate(
    "component_cashflow",
    lambda store, args: components.renewal_cashflow(
        store, as_of=args.as_of, horizon_years=args.horizon_years
    ),
)
