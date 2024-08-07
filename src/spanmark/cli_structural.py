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
    registers,
    seismic,
    settlement,
    tendons,
)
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
    forward_register_tail,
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
forward_register_tail(
    "fatigue",
    "detail_id",
    fatigue.list_details,
    fatigue.detail_assessment,
    fatigue.fatigue_attention,
    fatigue.transition_detail,
    as_of=True,
)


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
forward_register_tail(
    "seismic",
    "device_id",
    seismic.list_devices,
    seismic.device_assessment,
    seismic.seismic_attention,
    seismic.transition_device,
)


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
forward_register_tail(
    "tendon",
    "tendon_id",
    tendons.list_tendons,
    tendons.tendon_assessment,
    tendons.tendon_attention,
    tendons.transition_tendon,
)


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
forward_register_tail(
    "settlement",
    "point_id",
    settlement.list_points,
    settlement.point_assessment,
    settlement.settlement_attention,
    settlement.transition_point,
)


def add_fender_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "fender")
    add = _add_leaf(group, "fender_add")
    _required(add, "--code", "--location", "--installed-on")
    _choice(add, "--type", fenders.FENDER_TYPES, required=True)
    _required_float(
        add,
        "--rated-energy-kj",
        "--rated-reaction-kn",
        "--rated-deflection-mm",
        "--design-vessel-tonnes",
    )
    _required_int(add, "--condition")
    reading = _reading_leaf(group, "fender_reading", "fender_id")
    _required_float(reading, "--deflection-mm", "--permanent-set-mm", "--panel-damage-pct")
    _list_leaf(group, "fender_list")
    _assess_leaf(group, "fender_assess", "fender_id")
    _attention_leaf(group, "fender_attention")
    _status_leaf(group, "fender_status", "fender_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "fender_add",
    fenders.register_fender,
    "code",
    "location",
    "rated_energy_kj",
    "rated_reaction_kn",
    "rated_deflection_mm",
    "design_vessel_tonnes",
    "installed_on",
    fender_type="type",
)
forward_register_reading(
    "fender_reading",
    fenders.record_deflection,
    "fender_id",
    "deflection_mm",
    "permanent_set_mm",
    "panel_damage_pct",
)
forward_register_tail(
    "fender",
    "fender_id",
    fenders.list_fenders,
    fenders.fender_assessment,
    fenders.fender_attention,
    fenders.transition_fender,
)


def add_anchor_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "anchor")
    add = _add_leaf(group, "anchor_add")
    _required(add, "--code", "--location", "--installed-on")
    _choice(add, "--type", anchors.ANCHOR_TYPES, required=True)
    _required_float(
        add,
        "--design-load-kn",
        "--lock-off-load-kn",
        "--free-length-m",
        "--bonded-length-m",
    )
    _required_int(add, "--condition")
    reading = _reading_leaf(group, "anchor_reading", "anchor_id")
    _required_float(reading, "--lift-off-load-kn", "--head-displacement-mm", "--corrosion-pct")
    _list_leaf(group, "anchor_list")
    _assess_leaf(group, "anchor_assess", "anchor_id")
    _attention_leaf(group, "anchor_attention")
    _status_leaf(group, "anchor_status", "anchor_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "anchor_add",
    anchors.register_anchor,
    "code",
    "location",
    "design_load_kn",
    "lock_off_load_kn",
    "free_length_m",
    "bonded_length_m",
    "installed_on",
    anchor_type="type",
)
forward_register_reading(
    "anchor_reading",
    anchors.record_lift_off,
    "anchor_id",
    "lift_off_load_kn",
    "head_displacement_mm",
    "corrosion_pct",
)
forward_register_tail(
    "anchor",
    "anchor_id",
    anchors.list_anchors,
    anchors.anchor_assessment,
    anchors.anchor_attention,
    anchors.transition_anchor,
)
