"""CLI commands for component registers (joints, bearings, coatings).

Each register group is a thin parse-and-delegate surface over its
domain module; derivations stay in the domain layer.
"""

from __future__ import annotations

from spanmark import (
    barriers,
    bearings,
    cables,
    coatings,
    components,
    drainage,
    fatigue,
    joints,
    registers,
    trends,
)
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
    forward,
)


def _status_leaf(group: Subparsers, command: str, id_name: str, statuses: tuple[str, ...]) -> None:
    """Lifecycle status leaf shared by every component register.

    Every register moves through the same CLI shape — component id
    plus a status word from its own status set — so the shape is
    declared once and each group supplies only its names.
    """
    status = _leaf(group, "status", command)
    _ids(status, id_name)
    _choice(status, "status", statuses)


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
    _status_leaf(group, "joint_status", "joint_id", joints.JOINT_STATUSES)


forward(
    "joint_add",
    joints.register_joint,
    "actor",
    "bridge_id",
    "code",
    "location",
    "installed_on",
    "condition",
    joint_type="type",
    movement_capacity_mm="capacity_mm",
)
forward(
    "joint_reading",
    joints.record_reading,
    "actor",
    "joint_id",
    "measured_on",
    "gap_mm",
    "temperature_c",
    "measured_by",
)
forward("joint_list", joints.list_joints, ".bridge_id")
forward("joint_assess", joints.joint_assessment, ".joint_id", "as_of")
forward("joint_attention", joints.joints_needing_attention, "as_of")
forward("joint_status", joints.transition_joint, "actor", "joint_id", "status")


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
    _status_leaf(group, "bearing_status", "bearing_id", registers.COMPONENT_STATUSES)


forward(
    "bearing_add",
    bearings.register_bearing,
    "actor",
    "bridge_id",
    "code",
    "location",
    "installed_on",
    "design_life_years",
    "vertical_capacity_kn",
    "condition",
    bearing_type="type",
)
forward(
    "bearing_reading",
    bearings.record_offset,
    "actor",
    "bearing_id",
    "measured_on",
    "offset_mm",
    "rotation_mrad",
    "measured_by",
)
forward("bearing_list", bearings.list_bearings, ".bridge_id")
forward("bearing_assess", bearings.bearing_assessment, ".bearing_id", "as_of")
forward("bearing_programme", bearings.replacement_programme, "as_of", "horizon_years")
forward("bearing_status", bearings.transition_bearing, "actor", "bearing_id", "status")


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
    _status_leaf(group, "coating_status", "coating_id", registers.COMPONENT_STATUSES)


forward(
    "coating_add",
    coatings.register_coating,
    "actor",
    "bridge_id",
    "code",
    "zone",
    "system",
    "applied_on",
    "expected_life_years",
    "area_m2",
    "dry_film_um",
    "condition",
)
forward(
    "coating_reading",
    coatings.record_breakdown,
    "actor",
    "coating_id",
    "measured_on",
    "breakdown_pct",
    "measured_by",
)
forward("coating_list", coatings.list_coatings, ".bridge_id")
forward("coating_assess", coatings.coating_assessment, ".coating_id", "as_of")
forward("coating_programme", coatings.recoat_programme, "as_of", "horizon_years")
forward("coating_status", coatings.transition_coating, "actor", "coating_id", "status")


def add_component_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "component")
    attention = _leaf(group, "attention", "component_attention")
    _required(attention, "--as-of")
    cashflow = _leaf(group, "cashflow", "component_cashflow")
    _required(cashflow, "--as-of")
    _int_default(cashflow, "--horizon-years", 10)
    trend = _leaf(group, "trend", "component_trend")
    _choice(trend, "register", trends.REGISTERS)
    _ids(trend, "component_id")


forward("component_attention", components.component_attention, "as_of")
forward("component_cashflow", components.renewal_cashflow, "as_of", "horizon_years")
forward("component_trend", trends.component_trend, ".register", ".component_id")


def add_drainage_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "drainage")
    add = _leaf(group, "add", "drainage_add")
    _ids(add, "bridge_id")
    _required(add, "--code", "--location", "--installed-on")
    _choice(add, "--kind", drainage.DRAINAGE_KINDS, required=True)
    _required_float(add, "--catchment-m2", "--runoff-coefficient", "--capacity-l-s")
    _required_int(add, "--condition")
    reading = _leaf(group, "reading", "drainage_reading")
    _ids(reading, "drainage_id")
    _required(reading, "--measured-on", "--measured-by")
    _required_float(reading, "--blockage-pct")
    listing = _leaf(group, "list", "drainage_list")
    _ids(listing, "bridge_id")
    assess = _leaf(group, "assess", "drainage_assess")
    _ids(assess, "drainage_id")
    _leaf(group, "attention", "drainage_attention")
    _status_leaf(group, "drainage_status", "drainage_id", registers.COMPONENT_STATUSES)


forward(
    "drainage_add",
    drainage.register_drainage,
    "actor",
    "bridge_id",
    "code",
    "kind",
    "location",
    "catchment_m2",
    "runoff_coefficient",
    "capacity_l_s",
    "installed_on",
    "condition",
)
forward(
    "drainage_reading",
    drainage.record_blockage,
    "actor",
    "drainage_id",
    "measured_on",
    "blockage_pct",
    "measured_by",
)
forward("drainage_list", drainage.list_drainage, ".bridge_id")
forward("drainage_assess", drainage.drainage_assessment, ".drainage_id")
forward("drainage_attention", drainage.drainage_attention)
forward("drainage_status", drainage.transition_drainage, "actor", "drainage_id", "status")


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
