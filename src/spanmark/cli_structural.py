"""CLI commands for structural component registers.

Barriers, stay cables, and fatigue details guard the structure
itself rather than the deck surface, so their command groups live
apart from the deck registers in cli_registers. Each group is a
thin parse-and-delegate surface over its domain module.
"""

from __future__ import annotations

from spanmark import barriers, cables, fatigue, registers, seismic, settlement, tendons
from spanmark.cli import (
    Subparsers,
    _add_leaf,
    _assess_leaf,
    _attention_leaf,
    _choice,
    _group,
    _ids,
    _leaf,
    _list_leaf,
    _reading_leaf,
    _required,
    _required_float,
    _required_int,
    _status_leaf,
    forward,
    forward_register_add,
    forward_register_reading,
)


def add_barrier_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "barrier")
    add = _add_leaf(group, "barrier_add")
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
    _list_leaf(group, "barrier_list")
    _assess_leaf(group, "barrier_assess", "barrier_id")
    _attention_leaf(group, "barrier_attention")
    _status_leaf(group, "barrier_status", "barrier_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "barrier_add",
    barriers.register_barrier,
    "code",
    "side",
    "containment",
    "length_m",
    "height_m",
    "installed_on",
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
    add = _add_leaf(group, "cable_add")
    _required(add, "--code", "--anchor-location", "--installed-on")
    _choice(add, "--plane", cables.CABLE_PLANES, required=True)
    _required_int(add, "--strand-count", "--condition")
    _required_float(add, "--design-tension-kn")
    reading = _reading_leaf(group, "cable_reading", "cable_id")
    _required_float(reading, "--tension-kn")
    _required_int(reading, "--broken-wires")
    _list_leaf(group, "cable_list")
    _assess_leaf(group, "cable_assess", "cable_id")
    _attention_leaf(group, "cable_attention")
    fan = _leaf(group, "fan", "cable_fan")
    _ids(fan, "bridge_id")
    _status_leaf(group, "cable_status", "cable_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "cable_add",
    cables.register_cable,
    "code",
    "plane",
    "anchor_location",
    "strand_count",
    "design_tension_kn",
    "installed_on",
)
forward_register_reading(
    "cable_reading", cables.record_tension, "cable_id", "tension_kn", "broken_wires"
)
forward("cable_list", cables.list_cables, ".bridge_id")
forward("cable_assess", cables.cable_assessment, ".cable_id")
forward("cable_attention", cables.cable_attention)
forward("cable_fan", cables.fan_summary, ".bridge_id")
forward("cable_status", cables.transition_cable, "actor", "cable_id", "status")


def add_fatigue_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "fatigue")
    add = _add_leaf(group, "fatigue_add")
    _required(add, "--code", "--location", "--installed-on")
    _choice(add, "--category", tuple(fatigue.DETAIL_CATEGORIES), required=True)
    _required_float(add, "--stress-range-mpa", "--critical-crack-mm")
    _required_int(add, "--cycles-per-year", "--condition")
    reading = _reading_leaf(group, "fatigue_reading", "detail_id")
    _required_float(reading, "--crack-length-mm")
    _list_leaf(group, "fatigue_list")
    _assess_leaf(group, "fatigue_assess", "detail_id", as_of=True)
    _attention_leaf(group, "fatigue_attention", as_of=True)
    _status_leaf(group, "fatigue_status", "detail_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "fatigue_add",
    fatigue.register_detail,
    "code",
    "location",
    "stress_range_mpa",
    "cycles_per_year",
    "critical_crack_mm",
    "installed_on",
    detail_category="category",
)
forward_register_reading("fatigue_reading", fatigue.record_crack, "detail_id", "crack_length_mm")
forward("fatigue_list", fatigue.list_details, ".bridge_id")
forward("fatigue_assess", fatigue.detail_assessment, ".detail_id", "as_of")
forward("fatigue_attention", fatigue.fatigue_attention, "as_of")
forward("fatigue_status", fatigue.transition_detail, "actor", "detail_id", "status")


def add_seismic_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "seismic")
    add = _add_leaf(group, "seismic_add")
    _required(add, "--code", "--location", "--installed-on")
    _choice(add, "--type", seismic.DEVICE_TYPES, required=True)
    _required_float(add, "--design-displacement-mm", "--force-capacity-kn", "--gap-mm")
    _required_int(add, "--condition")
    reading = _reading_leaf(group, "seismic_reading", "device_id")
    _required_float(reading, "--displacement-mm", "--force-kn")
    _list_leaf(group, "seismic_list")
    _assess_leaf(group, "seismic_assess", "device_id")
    _attention_leaf(group, "seismic_attention")
    _status_leaf(group, "seismic_status", "device_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "seismic_add",
    seismic.register_device,
    "code",
    "location",
    "design_displacement_mm",
    "force_capacity_kn",
    "gap_mm",
    "installed_on",
    device_type="type",
)
forward_register_reading(
    "seismic_reading", seismic.record_movement, "device_id", "displacement_mm", "force_kn"
)
forward("seismic_list", seismic.list_devices, ".bridge_id")
forward("seismic_assess", seismic.device_assessment, ".device_id")
forward("seismic_attention", seismic.seismic_attention)
forward("seismic_status", seismic.transition_device, "actor", "device_id", "status")


def add_tendon_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "tendon")
    add = _add_leaf(group, "tendon_add")
    _required(add, "--code", "--location", "--grouted-on")
    _choice(add, "--duct-type", tendons.DUCT_TYPES, required=True)
    _required_int(add, "--strand-count", "--condition")
    _required_float(
        add,
        "--strand-area-mm2",
        "--ultimate-strength-mpa",
        "--jacking-force-kn",
        "--length-m",
    )
    reading = _reading_leaf(group, "tendon_reading", "tendon_id")
    _required_float(reading, "--lift-off-force-kn", "--grout-void-pct")
    _required_int(reading, "--broken-strands")
    _list_leaf(group, "tendon_list")
    _assess_leaf(group, "tendon_assess", "tendon_id")
    _attention_leaf(group, "tendon_attention")
    _status_leaf(group, "tendon_status", "tendon_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "tendon_add",
    tendons.register_tendon,
    "code",
    "location",
    "duct_type",
    "strand_count",
    "strand_area_mm2",
    "ultimate_strength_mpa",
    "jacking_force_kn",
    "length_m",
    "grouted_on",
)
forward_register_reading(
    "tendon_reading",
    tendons.record_lift_off,
    "tendon_id",
    "lift_off_force_kn",
    "broken_strands",
    "grout_void_pct",
)
forward("tendon_list", tendons.list_tendons, ".bridge_id")
forward("tendon_assess", tendons.tendon_assessment, ".tendon_id")
forward("tendon_attention", tendons.tendon_attention)
forward("tendon_status", tendons.transition_tendon, "actor", "tendon_id", "status")


def add_settlement_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "settlement")
    add = _add_leaf(group, "settlement_add")
    _required(add, "--code", "--support", "--installed-on")
    _choice(add, "--support-type", settlement.SUPPORT_TYPES, required=True)
    _required_float(
        add,
        "--baseline-elevation-m",
        "--allowable-settlement-mm",
        "--span-to-adjacent-m",
    )
    _required_int(add, "--condition")
    reading = _reading_leaf(group, "settlement_reading", "point_id")
    _required_float(reading, "--elevation-m", "--tilt-mm-per-m")
    _list_leaf(group, "settlement_list")
    _assess_leaf(group, "settlement_assess", "point_id")
    _attention_leaf(group, "settlement_attention")
    _status_leaf(group, "settlement_status", "point_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "settlement_add",
    settlement.register_point,
    "code",
    "support",
    "support_type",
    "baseline_elevation_m",
    "allowable_settlement_mm",
    "span_to_adjacent_m",
    "installed_on",
)
forward_register_reading(
    "settlement_reading", settlement.record_levelling, "point_id", "elevation_m", "tilt_mm_per_m"
)
forward("settlement_list", settlement.list_points, ".bridge_id")
forward("settlement_assess", settlement.point_assessment, ".point_id")
forward("settlement_attention", settlement.settlement_attention)
forward("settlement_status", settlement.transition_point, "actor", "point_id", "status")
