"""CLI commands for deck component registers.

Joints, bearings, coatings, and drainage sit on or under the deck
surface; structural registers live in cli_structural. Each group
is a thin parse-and-delegate surface over its domain module;
derivations stay in the domain layer.
"""

from __future__ import annotations

from spanmark import (
    access,
    bearings,
    cathodic,
    coatings,
    components,
    dehumidification,
    drainage,
    joints,
    lighting,
    registers,
    sensors,
    surfacing,
    trends,
)
from spanmark.cli import (
    Subparsers,
    _add_leaf,
    _assess_leaf,
    _attention_leaf,
    _choice,
    _group,
    _ids,
    _int_default,
    _leaf,
    _list_leaf,
    _programme_leaf,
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


def add_joint_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "joint")
    add = _add_leaf(group, "joint_add")
    _required(add, "--code", "--location", "--installed-on")
    _choice(add, "--type", joints.JOINT_TYPES, required=True)
    _required_float(add, "--capacity-mm")
    _required_int(add, "--condition")
    reading = _reading_leaf(group, "joint_reading", "joint_id")
    _required_float(reading, "--gap-mm", "--temperature-c")
    _list_leaf(group, "joint_list")
    _assess_leaf(group, "joint_assess", "joint_id", as_of=True)
    _attention_leaf(group, "joint_attention", as_of=True)
    _status_leaf(group, "joint_status", "joint_id", joints.JOINT_STATUSES)


forward_register_add(
    "joint_add",
    joints.register_joint,
    "code",
    "location",
    "installed_on",
    joint_type="type",
    movement_capacity_mm="capacity_mm",
)
forward_register_reading(
    "joint_reading", joints.record_reading, "joint_id", "gap_mm", "temperature_c"
)
forward("joint_list", joints.list_joints, ".bridge_id")
forward("joint_assess", joints.joint_assessment, ".joint_id", "as_of")
forward("joint_attention", joints.joints_needing_attention, "as_of")
forward("joint_status", joints.transition_joint, "actor", "joint_id", "status")


def add_bearing_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "bearing")
    add = _add_leaf(group, "bearing_add")
    _required(add, "--code", "--location", "--installed-on")
    _choice(add, "--type", bearings.BEARING_TYPES, required=True)
    _required_int(add, "--design-life-years", "--condition")
    _required_float(add, "--vertical-capacity-kn")
    reading = _reading_leaf(group, "bearing_reading", "bearing_id")
    _required_float(reading, "--offset-mm", "--rotation-mrad")
    _list_leaf(group, "bearing_list")
    _assess_leaf(group, "bearing_assess", "bearing_id", as_of=True)
    _programme_leaf(group, "bearing_programme")
    _status_leaf(group, "bearing_status", "bearing_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "bearing_add",
    bearings.register_bearing,
    "code",
    "location",
    "installed_on",
    "design_life_years",
    "vertical_capacity_kn",
    bearing_type="type",
)
forward_register_reading(
    "bearing_reading", bearings.record_offset, "bearing_id", "offset_mm", "rotation_mrad"
)
forward("bearing_list", bearings.list_bearings, ".bridge_id")
forward("bearing_assess", bearings.bearing_assessment, ".bearing_id", "as_of")
forward("bearing_programme", bearings.replacement_programme, "as_of", "horizon_years")
forward("bearing_status", bearings.transition_bearing, "actor", "bearing_id", "status")


def add_coating_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "coating")
    add = _add_leaf(group, "coating_add")
    _required(add, "--code", "--zone", "--applied-on")
    _choice(add, "--system", coatings.COATING_SYSTEMS, required=True)
    _required_int(add, "--expected-life-years", "--dry-film-um", "--condition")
    _required_float(add, "--area-m2")
    reading = _reading_leaf(group, "coating_reading", "coating_id")
    _required_float(reading, "--breakdown-pct")
    _list_leaf(group, "coating_list")
    _assess_leaf(group, "coating_assess", "coating_id", as_of=True)
    _programme_leaf(group, "coating_programme")
    _status_leaf(group, "coating_status", "coating_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "coating_add",
    coatings.register_coating,
    "code",
    "zone",
    "system",
    "applied_on",
    "expected_life_years",
    "area_m2",
    "dry_film_um",
)
forward_register_reading(
    "coating_reading", coatings.record_breakdown, "coating_id", "breakdown_pct"
)
forward("coating_list", coatings.list_coatings, ".bridge_id")
forward("coating_assess", coatings.coating_assessment, ".coating_id", "as_of")
forward("coating_programme", coatings.recoat_programme, "as_of", "horizon_years")
forward("coating_status", coatings.transition_coating, "actor", "coating_id", "status")


def add_component_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "component")
    _attention_leaf(group, "component_attention", as_of=True)
    risk = _leaf(group, "risk", "component_risk")
    _required(risk, "--as-of")
    cashflow = _leaf(group, "cashflow", "component_cashflow")
    _required(cashflow, "--as-of")
    _int_default(cashflow, "--horizon-years", 10)
    trend = _leaf(group, "trend", "component_trend")
    _choice(trend, "register", trends.REGISTERS)
    _ids(trend, "component_id")
    crossings = _leaf(group, "crossings", "component_crossings")
    _required(crossings, "--as-of")
    _int_default(crossings, "--horizon-years", 10)


forward("component_attention", components.component_attention, "as_of")
forward("component_risk", components.bridge_component_risk, "as_of")
forward("component_cashflow", components.renewal_cashflow, "as_of", "horizon_years")
forward("component_trend", trends.component_trend, ".register", ".component_id")
forward("component_crossings", trends.fleet_crossings, "as_of", "horizon_years")


def add_drainage_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "drainage")
    add = _add_leaf(group, "drainage_add")
    _required(add, "--code", "--location", "--installed-on")
    _choice(add, "--kind", drainage.DRAINAGE_KINDS, required=True)
    _required_float(add, "--catchment-m2", "--runoff-coefficient", "--capacity-l-s")
    _required_int(add, "--condition")
    reading = _reading_leaf(group, "drainage_reading", "drainage_id")
    _required_float(reading, "--blockage-pct")
    _list_leaf(group, "drainage_list")
    _assess_leaf(group, "drainage_assess", "drainage_id")
    _attention_leaf(group, "drainage_attention")
    _status_leaf(group, "drainage_status", "drainage_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "drainage_add",
    drainage.register_drainage,
    "code",
    "kind",
    "location",
    "catchment_m2",
    "runoff_coefficient",
    "capacity_l_s",
    "installed_on",
)
forward_register_reading(
    "drainage_reading", drainage.record_blockage, "drainage_id", "blockage_pct"
)
forward("drainage_list", drainage.list_drainage, ".bridge_id")
forward("drainage_assess", drainage.drainage_assessment, ".drainage_id")
forward("drainage_attention", drainage.drainage_attention)
forward("drainage_status", drainage.transition_drainage, "actor", "drainage_id", "status")


def add_cathodic_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "cathodic")
    add = _add_leaf(group, "cathodic_add")
    _required(add, "--code", "--zone", "--installed-on")
    _choice(add, "--type", cathodic.SYSTEM_TYPES, required=True)
    _required_float(add, "--protected-area-m2", "--design-current-a")
    _required_int(add, "--anode-life-years", "--condition")
    reading = _reading_leaf(group, "cathodic_reading", "system_id")
    _required_float(reading, "--potential-mv", "--current-a")
    _list_leaf(group, "cathodic_list")
    _assess_leaf(group, "cathodic_assess", "system_id", as_of=True)
    _attention_leaf(group, "cathodic_attention", as_of=True)
    _programme_leaf(group, "cathodic_programme")
    _status_leaf(group, "cathodic_status", "system_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "cathodic_add",
    cathodic.register_system,
    "code",
    "zone",
    "protected_area_m2",
    "design_current_a",
    "anode_life_years",
    "installed_on",
    system_type="type",
)
forward_register_reading(
    "cathodic_reading", cathodic.record_potential, "system_id", "potential_mv", "current_a"
)
forward("cathodic_list", cathodic.list_systems, ".bridge_id")
forward("cathodic_assess", cathodic.system_assessment, ".system_id", "as_of")
forward("cathodic_attention", cathodic.cathodic_attention, "as_of")
forward("cathodic_programme", cathodic.anode_renewal_programme, "as_of", "horizon_years")
forward("cathodic_status", cathodic.transition_system, "actor", "system_id", "status")


def add_surfacing_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "surfacing")
    add = _add_leaf(group, "surfacing_add")
    _required(add, "--code", "--location", "--laid-on")
    _choice(add, "--type", surfacing.SURFACE_TYPES, required=True)
    _required_float(add, "--area-m2", "--thickness-mm", "--required-skid")
    _required_int(add, "--design-life-years", "--condition")
    reading = _reading_leaf(group, "surfacing_reading", "layer_id")
    _required_float(reading, "--skid-resistance", "--rut-depth-mm", "--delamination-pct")
    _list_leaf(group, "surfacing_list")
    _assess_leaf(group, "surfacing_assess", "layer_id", as_of=True)
    _attention_leaf(group, "surfacing_attention", as_of=True)
    _programme_leaf(group, "surfacing_programme")
    _status_leaf(group, "surfacing_status", "layer_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "surfacing_add",
    surfacing.register_layer,
    "code",
    "location",
    "area_m2",
    "thickness_mm",
    "design_life_years",
    "required_skid",
    "laid_on",
    surface_type="type",
)
forward_register_reading(
    "surfacing_reading",
    surfacing.record_survey,
    "layer_id",
    "skid_resistance",
    "rut_depth_mm",
    "delamination_pct",
)
forward_register_tail(
    "surfacing",
    "layer_id",
    surfacing.list_layers,
    surfacing.layer_assessment,
    surfacing.surfacing_attention,
    surfacing.transition_layer,
    as_of=True,
)
forward("surfacing_programme", surfacing.resurfacing_programme, "as_of", "horizon_years")


def add_sensor_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "sensor")
    add = _add_leaf(group, "sensor_add")
    _required(add, "--code", "--location", "--last-calibrated-on", "--installed-on")
    _choice(add, "--type", sensors.SENSOR_TYPES, required=True)
    _required_float(add, "--sampling-hz")
    _required_int(add, "--calibration-interval-months", "--condition")
    reading = _reading_leaf(group, "sensor_reading", "sensor_id")
    _required_float(reading, "--battery-pct", "--completeness-pct", "--drift-pct")
    _list_leaf(group, "sensor_list")
    _assess_leaf(group, "sensor_assess", "sensor_id", as_of=True)
    _attention_leaf(group, "sensor_attention", as_of=True)
    _status_leaf(group, "sensor_status", "sensor_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "sensor_add",
    sensors.register_sensor,
    "code",
    "location",
    "sampling_hz",
    "calibration_interval_months",
    "last_calibrated_on",
    "installed_on",
    sensor_type="type",
)
forward_register_reading(
    "sensor_reading",
    sensors.record_health,
    "sensor_id",
    "battery_pct",
    "completeness_pct",
    "drift_pct",
)
forward_register_tail(
    "sensor",
    "sensor_id",
    sensors.list_sensors,
    sensors.sensor_assessment,
    sensors.sensor_attention,
    sensors.transition_sensor,
    as_of=True,
)


def add_lighting_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "lighting")
    add = _add_leaf(group, "lighting_add")
    _required(add, "--code", "--location", "--installed-on", "--relamp-cost")
    _choice(add, "--type", lighting.LAMP_TYPES, required=True)
    _required_float(add, "--column-height-m", "--required-lux")
    _required_int(add, "--wattage-w", "--design-life-years", "--condition")
    reading = _reading_leaf(group, "lighting_reading", "unit_id")
    _required_float(reading, "--average-lux", "--minimum-lux")
    _required_int(reading, "--outages")
    _list_leaf(group, "lighting_list")
    _assess_leaf(group, "lighting_assess", "unit_id", as_of=True)
    _attention_leaf(group, "lighting_attention", as_of=True)
    _programme_leaf(group, "lighting_programme")
    _status_leaf(group, "lighting_status", "unit_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "lighting_add",
    lighting.register_unit,
    "code",
    "location",
    "column_height_m",
    "wattage_w",
    "required_lux",
    "design_life_years",
    "installed_on",
    cents={"relamp_cost_cents": "relamp_cost"},
    lamp_type="type",
)
forward_register_reading(
    "lighting_reading",
    lighting.record_survey,
    "unit_id",
    "average_lux",
    "minimum_lux",
    "outages",
)
forward_register_tail(
    "lighting",
    "unit_id",
    lighting.list_units,
    lighting.unit_assessment,
    lighting.lighting_attention,
    lighting.transition_unit,
    as_of=True,
)
forward("lighting_programme", lighting.relamp_programme, "as_of", "horizon_years")


def add_dehumidification_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "dehumidification")
    add = _add_leaf(group, "dehumidification_add")
    _required(add, "--code", "--location", "--installed-on", "--renewal-cost")
    _choice(add, "--space", dehumidification.PROTECTED_SPACES, required=True)
    _required_float(add, "--capacity-kg-day", "--target-rh-pct")
    _required_int(add, "--design-life-years", "--condition")
    reading = _reading_leaf(group, "dehumidification_reading", "system_id")
    _required_float(reading, "--relative-humidity-pct", "--temperature-c", "--downtime-hours")
    _list_leaf(group, "dehumidification_list")
    _assess_leaf(group, "dehumidification_assess", "system_id", as_of=True)
    _attention_leaf(group, "dehumidification_attention", as_of=True)
    _programme_leaf(group, "dehumidification_programme")
    _status_leaf(group, "dehumidification_status", "system_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "dehumidification_add",
    dehumidification.register_system,
    "code",
    "location",
    "capacity_kg_day",
    "target_rh_pct",
    "design_life_years",
    "installed_on",
    cents={"renewal_cost_cents": "renewal_cost"},
    protected_space="space",
)
forward_register_reading(
    "dehumidification_reading",
    dehumidification.record_climate,
    "system_id",
    "relative_humidity_pct",
    "temperature_c",
    "downtime_hours",
)
forward_register_tail(
    "dehumidification",
    "system_id",
    dehumidification.list_systems,
    dehumidification.system_assessment,
    dehumidification.dehumidification_attention,
    dehumidification.transition_system,
    as_of=True,
)
forward(
    "dehumidification_programme",
    dehumidification.renewal_programme,
    "as_of",
    "horizon_years",
)


def add_access_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "access")
    add = _add_leaf(group, "access_add")
    _required(add, "--code", "--location", "--installed-on", "--renewal-cost")
    _choice(add, "--unit-type", access.UNIT_TYPES, required=True)
    _required_float(add, "--rated-load-kg", "--reach-m")
    _required_int(add, "--design-life-years", "--condition")
    reading = _reading_leaf(group, "access_reading", "unit_id")
    _required_float(reading, "--load-test-kg", "--deflection-mm", "--corrosion-pct")
    _list_leaf(group, "access_list")
    _assess_leaf(group, "access_assess", "unit_id", as_of=True)
    _attention_leaf(group, "access_attention", as_of=True)
    _programme_leaf(group, "access_programme")
    _status_leaf(group, "access_status", "unit_id", registers.COMPONENT_STATUSES)


forward_register_add(
    "access_add",
    access.register_unit,
    "code",
    "location",
    "unit_type",
    "rated_load_kg",
    "reach_m",
    "design_life_years",
    "installed_on",
    cents={"renewal_cost_cents": "renewal_cost"},
)
forward_register_reading(
    "access_reading",
    access.record_proof,
    "unit_id",
    "load_test_kg",
    "deflection_mm",
    "corrosion_pct",
)
forward_register_tail(
    "access",
    "unit_id",
    access.list_units,
    access.unit_assessment,
    access.access_attention,
    access.transition_unit,
    as_of=True,
)
forward("access_programme", access.renewal_programme, "as_of", "horizon_years")
