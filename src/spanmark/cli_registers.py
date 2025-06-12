"""CLI commands for deck component registers.

Joints, bearings, coatings, and drainage sit on or under the deck
surface; structural registers live in cli_structural. Each group
is a thin parse-and-delegate surface over its domain module;
derivations stay in the domain layer.
"""

from __future__ import annotations

from spanmark import (
    access,
    barrier_machines,
    bearings,
    cathodic,
    coatings,
    components,
    dehumidification,
    drainage,
    generators,
    joints,
    lighting,
    machinery,
    navmarks,
    pumps,
    sensors,
    signals,
    surfacing,
    tide_gauges,
    trends,
    wim,
)
from spanmark.cli import (
    Subparsers,
    _add_leaf,
    _attention_leaf,
    _choice,
    _dated_leaf,
    _group,
    _ids,
    _int_default,
    _leaf,
    _reading_leaf,
    _required_float,
    _required_int,
    _tail_leaves,
    forward,
    forward_programme,
    forward_register_add,
    forward_register_reading,
    forward_register_tail,
)


def add_joint_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "joint")
    add = _add_leaf(group, "joint_add")
    _choice(add, "--type", joints.JOINT_TYPES, required=True)
    _required_float(add, "--capacity-mm")
    reading = _reading_leaf(group, "joint_reading", "joint_id")
    _required_float(reading, "--gap-mm", "--temperature-c")
    _tail_leaves(group, "joint", "joint_id", joints.JOINT_STATUSES, as_of=True)


forward_register_add(
    "joint_add", joints.register_joint, joint_type="type", movement_capacity_mm="capacity_mm"
)
forward_register_reading("joint_reading", joints.record_reading)
forward("joint_list", joints.list_joints, ".bridge_id")
forward("joint_assess", joints.joint_assessment, ".joint_id", "as_of")
forward("joint_attention", joints.joints_needing_attention, "as_of")
forward("joint_status", joints.transition_joint, "actor", "joint_id", "status")


def add_bearing_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "bearing")
    add = _add_leaf(group, "bearing_add")
    _choice(add, "--type", bearings.BEARING_TYPES, required=True)
    _required_int(add, "--design-life-years")
    _required_float(add, "--vertical-capacity-kn")
    reading = _reading_leaf(group, "bearing_reading", "bearing_id")
    _required_float(reading, "--offset-mm", "--rotation-mrad")
    _tail_leaves(group, "bearing", "bearing_id", as_of=True, attention=False, programme=True)


forward_register_add("bearing_add", bearings.register_bearing, bearing_type="type")
forward_register_reading("bearing_reading", bearings.record_offset)
forward("bearing_list", bearings.list_bearings, ".bridge_id")
forward("bearing_assess", bearings.bearing_assessment, ".bearing_id", "as_of")
forward_programme("bearing_programme", bearings.replacement_programme)
forward("bearing_status", bearings.transition_bearing, "actor", "bearing_id", "status")


def add_coating_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "coating")
    add = _add_leaf(group, "coating_add", place="--zone", dated="--applied-on")
    _choice(add, "--system", coatings.COATING_SYSTEMS, required=True)
    _required_int(add, "--expected-life-years", "--dry-film-um")
    _required_float(add, "--area-m2")
    reading = _reading_leaf(group, "coating_reading", "coating_id")
    _required_float(reading, "--breakdown-pct")
    _tail_leaves(group, "coating", "coating_id", as_of=True, attention=False, programme=True)


forward_register_add("coating_add", coatings.register_coating)
forward_register_reading("coating_reading", coatings.record_breakdown)
forward("coating_list", coatings.list_coatings, ".bridge_id")
forward("coating_assess", coatings.coating_assessment, ".coating_id", "as_of")
forward_programme("coating_programme", coatings.recoat_programme)
forward("coating_status", coatings.transition_coating, "actor", "coating_id", "status")


def add_component_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "component")
    _attention_leaf(group, "component_attention", as_of=True)
    _dated_leaf(group, "risk", "component_risk")
    cashflow = _dated_leaf(group, "cashflow", "component_cashflow")
    _int_default(cashflow, "--horizon-years", 10)
    trend = _leaf(group, "trend", "component_trend")
    _choice(trend, "register", trends.REGISTERS)
    _ids(trend, "component_id")
    crossings = _dated_leaf(group, "crossings", "component_crossings")
    _int_default(crossings, "--horizon-years", 10)
    channel = _dated_leaf(group, "channel", "component_channel")
    _ids(channel, "bridge_id")
    _dated_leaf(group, "channels", "component_channels")


forward("component_attention", components.component_attention, "as_of")
forward("component_risk", components.bridge_component_risk, "as_of")
forward_programme("component_cashflow", components.renewal_cashflow)
forward("component_trend", trends.component_trend, ".register", ".component_id")
forward_programme("component_crossings", trends.fleet_crossings)
forward("component_channel", components.channel_readiness, ".bridge_id", "as_of")
forward("component_channels", components.fleet_channel_readiness, "as_of")


def add_drainage_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "drainage")
    add = _add_leaf(group, "drainage_add")
    _choice(add, "--kind", drainage.DRAINAGE_KINDS, required=True)
    _required_float(add, "--catchment-m2", "--runoff-coefficient", "--capacity-l-s")
    reading = _reading_leaf(group, "drainage_reading", "drainage_id")
    _required_float(reading, "--blockage-pct")
    _tail_leaves(group, "drainage", "drainage_id")


forward_register_add("drainage_add", drainage.register_drainage)
forward_register_reading("drainage_reading", drainage.record_blockage)
forward("drainage_list", drainage.list_drainage, ".bridge_id")
forward("drainage_assess", drainage.drainage_assessment, ".drainage_id")
forward("drainage_attention", drainage.drainage_attention)
forward("drainage_status", drainage.transition_drainage, "actor", "drainage_id", "status")


def add_cathodic_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "cathodic")
    add = _add_leaf(group, "cathodic_add", place="--zone")
    _choice(add, "--type", cathodic.SYSTEM_TYPES, required=True)
    _required_float(add, "--protected-area-m2", "--design-current-a")
    _required_int(add, "--anode-life-years")
    reading = _reading_leaf(group, "cathodic_reading", "system_id")
    _required_float(reading, "--potential-mv", "--current-a")
    _tail_leaves(group, "cathodic", "system_id", as_of=True, programme=True)


forward_register_add("cathodic_add", cathodic.register_system, system_type="type")
forward_register_reading("cathodic_reading", cathodic.record_potential)
forward("cathodic_list", cathodic.list_systems, ".bridge_id")
forward("cathodic_assess", cathodic.system_assessment, ".system_id", "as_of")
forward("cathodic_attention", cathodic.cathodic_attention, "as_of")
forward_programme("cathodic_programme", cathodic.anode_renewal_programme)
forward("cathodic_status", cathodic.transition_system, "actor", "system_id", "status")


def add_surfacing_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "surfacing")
    add = _add_leaf(group, "surfacing_add", dated="--laid-on")
    _choice(add, "--type", surfacing.SURFACE_TYPES, required=True)
    _required_float(add, "--area-m2", "--thickness-mm", "--required-skid")
    _required_int(add, "--design-life-years")
    reading = _reading_leaf(group, "surfacing_reading", "layer_id")
    _required_float(reading, "--skid-resistance", "--rut-depth-mm", "--delamination-pct")
    _tail_leaves(group, "surfacing", "layer_id", as_of=True, programme=True)


forward_register_add("surfacing_add", surfacing.register_layer, surface_type="type")
forward_register_reading("surfacing_reading", surfacing.record_survey)
forward_register_tail(
    "surfacing",
    "layer_id",
    surfacing.list_layers,
    surfacing.layer_assessment,
    surfacing.surfacing_attention,
    surfacing.transition_layer,
    as_of=True,
)
forward_programme("surfacing_programme", surfacing.resurfacing_programme)


def add_sensor_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "sensor")
    add = _add_leaf(group, "sensor_add", extra=("--last-calibrated-on",))
    _choice(add, "--type", sensors.SENSOR_TYPES, required=True)
    _required_float(add, "--sampling-hz")
    _required_int(add, "--calibration-interval-months")
    reading = _reading_leaf(group, "sensor_reading", "sensor_id")
    _required_float(reading, "--battery-pct", "--completeness-pct", "--drift-pct")
    _tail_leaves(group, "sensor", "sensor_id", as_of=True)


forward_register_add("sensor_add", sensors.register_sensor, sensor_type="type")
forward_register_reading("sensor_reading", sensors.record_health)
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
    add = _add_leaf(group, "lighting_add", extra=("--relamp-cost",))
    _choice(add, "--type", lighting.LAMP_TYPES, required=True)
    _required_float(add, "--column-height-m", "--required-lux")
    _required_int(add, "--wattage-w", "--design-life-years")
    reading = _reading_leaf(group, "lighting_reading", "unit_id")
    _required_float(reading, "--average-lux", "--minimum-lux")
    _required_int(reading, "--outages")
    _tail_leaves(group, "lighting", "unit_id", as_of=True, programme=True)


forward_register_add(
    "lighting_add",
    lighting.register_unit,
    cents={"relamp_cost_cents": "relamp_cost"},
    lamp_type="type",
)
forward_register_reading("lighting_reading", lighting.record_survey)
forward_register_tail(
    "lighting",
    "unit_id",
    lighting.list_units,
    lighting.unit_assessment,
    lighting.lighting_attention,
    lighting.transition_unit,
    as_of=True,
)
forward_programme("lighting_programme", lighting.relamp_programme)


def add_dehumidification_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "dehumidification")
    add = _add_leaf(group, "dehumidification_add", extra=("--renewal-cost",))
    _choice(add, "--space", dehumidification.PROTECTED_SPACES, required=True)
    _required_float(add, "--capacity-kg-day", "--target-rh-pct")
    _required_int(add, "--design-life-years")
    reading = _reading_leaf(group, "dehumidification_reading", "system_id")
    _required_float(reading, "--relative-humidity-pct", "--temperature-c", "--downtime-hours")
    _tail_leaves(group, "dehumidification", "system_id", as_of=True, programme=True)


forward_register_add(
    "dehumidification_add",
    dehumidification.register_system,
    cents={"renewal_cost_cents": "renewal_cost"},
    protected_space="space",
)
forward_register_reading("dehumidification_reading", dehumidification.record_climate)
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
    add = _add_leaf(group, "access_add", extra=("--renewal-cost",))
    _choice(add, "--unit-type", access.UNIT_TYPES, required=True)
    _required_float(add, "--rated-load-kg", "--reach-m")
    _required_int(add, "--design-life-years")
    reading = _reading_leaf(group, "access_reading", "unit_id")
    _required_float(reading, "--load-test-kg", "--deflection-mm", "--corrosion-pct")
    _tail_leaves(group, "access", "unit_id", as_of=True, programme=True)


forward_register_add(
    "access_add", access.register_unit, cents={"renewal_cost_cents": "renewal_cost"}
)
forward_register_reading("access_reading", access.record_proof)
forward_register_tail(
    "access",
    "unit_id",
    access.list_units,
    access.unit_assessment,
    access.access_attention,
    access.transition_unit,
    as_of=True,
)
forward_programme("access_programme", access.renewal_programme)


def add_machinery_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "machinery")
    add = _add_leaf(group, "machinery_add", extra=("--renewal-cost",))
    _choice(add, "--unit-type", machinery.UNIT_TYPES, required=True)
    _required_float(add, "--rated-torque-knm", "--rated-power-kw", "--rated-current-a")
    _required_int(add, "--design-life-years")
    reading = _reading_leaf(group, "machinery_reading", "unit_id")
    _required_float(
        reading, "--current-a", "--vibration-mm-s", "--oil-temperature-c", "--operating-hours"
    )
    _tail_leaves(group, "machinery", "unit_id", as_of=True, programme=True)
    readiness = _dated_leaf(group, "readiness", "machinery_readiness")
    _ids(readiness, "bridge_id")


forward_register_add(
    "machinery_add", machinery.register_unit, cents={"renewal_cost_cents": "renewal_cost"}
)
forward_register_reading("machinery_reading", machinery.record_health)
forward_register_tail(
    "machinery",
    "unit_id",
    machinery.list_units,
    machinery.unit_assessment,
    machinery.machinery_attention,
    machinery.transition_unit,
    as_of=True,
)
forward_programme("machinery_programme", machinery.renewal_programme)
forward("machinery_readiness", machinery.opening_readiness, ".bridge_id", "as_of")


def add_navmark_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "navmark")
    add = _add_leaf(group, "navmark_add", extra=("--renewal-cost",))
    _choice(add, "--mark-type", navmarks.MARK_TYPES, required=True)
    _required_float(add, "--required-range-nm", "--lamp-watts", "--battery-capacity-ah")
    _required_int(add, "--design-life-years")
    reading = _reading_leaf(group, "navmark_reading", "unit_id")
    _required_float(
        reading, "--visible-range-nm", "--battery-voltage-v", "--lamp-current-a", "--outage-hours"
    )
    _tail_leaves(group, "navmark", "unit_id", as_of=True, programme=True)


forward_register_add(
    "navmark_add", navmarks.register_mark, cents={"renewal_cost_cents": "renewal_cost"}
)
forward_register_reading("navmark_reading", navmarks.record_observation)
forward_register_tail(
    "navmark",
    "unit_id",
    navmarks.list_marks,
    navmarks.mark_assessment,
    navmarks.navmark_attention,
    navmarks.transition_mark,
    as_of=True,
)
forward_programme("navmark_programme", navmarks.renewal_programme)


def add_tide_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "tide")
    add = _add_leaf(group, "tide_add", extra=("--renewal-cost",))
    _choice(add, "--gauge-type", tide_gauges.GAUGE_TYPES, required=True)
    _required_float(add, "--datum-offset-m", "--alert-level-m")
    _required_int(add, "--design-life-years")
    reading = _reading_leaf(group, "tide_reading", "gauge_id")
    _required_float(
        reading, "--water-level-m", "--rate-of-rise-m-h", "--battery-voltage-v", "--signal-pct"
    )
    _tail_leaves(group, "tide", "gauge_id", as_of=True, programme=True)
    flood = _dated_leaf(group, "flood", "tide_flood")
    _ids(flood, "bridge_id")
    _dated_leaf(group, "fleet", "tide_fleet")


forward_register_add(
    "tide_add", tide_gauges.register_gauge, cents={"renewal_cost_cents": "renewal_cost"}
)
forward_register_reading("tide_reading", tide_gauges.record_level)
forward_register_tail(
    "tide",
    "gauge_id",
    tide_gauges.list_gauges,
    tide_gauges.gauge_assessment,
    tide_gauges.tide_attention,
    tide_gauges.transition_gauge,
    as_of=True,
)
forward_programme("tide_programme", tide_gauges.renewal_programme)
forward("tide_flood", tide_gauges.flood_readiness, ".bridge_id", "as_of")
forward("tide_fleet", tide_gauges.fleet_flood_readiness, "as_of")


def _dated_register_group(
    subparsers: Subparsers,
    *,
    group_name: str,
    prefix: str,
    id_name: str,
    choice_flag: str,
    choice_values: tuple[str, ...],
    add_floats: tuple[str, ...],
    add_ints: tuple[str, ...],
    reading_floats: tuple[str, ...],
    reading_ints: tuple[str, ...] = (),
) -> Subparsers:
    """One dated register group: add, reading, and tail leaves.

    Registers added since the pump group share one CLI shape;
    each states only its flags, and the forwards below bind
    the same shape to its domain functions.
    """
    group = _group(subparsers, group_name)
    add = _add_leaf(group, f"{prefix}_add", extra=("--renewal-cost",))
    _choice(add, choice_flag, choice_values, required=True)
    if add_floats:
        _required_float(add, *add_floats)
    _required_int(add, *add_ints)
    reading = _reading_leaf(group, f"{prefix}_reading", id_name)
    if reading_floats:
        _required_float(reading, *reading_floats)
    if reading_ints:
        _required_int(reading, *reading_ints)
    _tail_leaves(group, prefix, id_name, as_of=True, programme=True)
    return group


def add_pump_commands(subparsers: Subparsers) -> None:
    group = _dated_register_group(
        subparsers,
        group_name="pump",
        prefix="pump",
        id_name="pump_id",
        choice_flag="--pump-type",
        choice_values=pumps.PUMP_TYPES,
        add_floats=("--rated-flow-l-s", "--rated-head-m", "--motor-kw"),
        add_ints=("--design-life-years",),
        reading_floats=(
            "--flow-l-s",
            "--head-m",
            "--current-a",
            "--vibration-mm-s",
            "--starts-per-hour",
        ),
    )
    readiness = _dated_leaf(group, "readiness", "pump_readiness")
    _ids(readiness, "bridge_id")
    _dated_leaf(group, "fleet", "pump_fleet")


forward_register_add(
    "pump_add", pumps.register_pump, cents={"renewal_cost_cents": "renewal_cost"}
)
forward_register_reading("pump_reading", pumps.record_run)
forward_register_tail(
    "pump",
    "pump_id",
    pumps.list_pumps,
    pumps.pump_assessment,
    pumps.pump_attention,
    pumps.transition_pump,
    as_of=True,
)
forward_programme("pump_programme", pumps.renewal_programme)
forward("pump_readiness", pumps.station_readiness, ".bridge_id", "as_of")
forward("pump_fleet", pumps.fleet_station_readiness, "as_of")


def add_generator_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "generator")
    add = _add_leaf(group, "generator_add", extra=("--renewal-cost",))
    _choice(add, "--fuel-type", generators.FUEL_TYPES, required=True)
    _required_float(add, "--rated-kw", "--tank-litres")
    _required_int(add, "--design-life-years")
    reading = _reading_leaf(group, "generator_reading", "generator_id")
    _required_float(
        reading, "--load-kw", "--fuel-litres", "--battery-voltage-v", "--run-hours"
    )
    _required_int(reading, "--starts-failed")
    _tail_leaves(group, "generator", "generator_id", as_of=True, programme=True)


forward_register_add(
    "generator_add", generators.register_generator, cents={"renewal_cost_cents": "renewal_cost"}
)
forward_register_reading("generator_reading", generators.record_test_run)
forward_register_tail(
    "generator",
    "generator_id",
    generators.list_generators,
    generators.generator_assessment,
    generators.generator_attention,
    generators.transition_generator,
    as_of=True,
)
forward_programme("generator_programme", generators.renewal_programme)


def add_wim_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "wim")
    add = _add_leaf(group, "wim_add", extra=("--renewal-cost",))
    _choice(add, "--sensor-type", wim.SENSOR_TYPES, required=True)
    _required_int(add, "--lanes", "--design-life-years")
    reading = _reading_leaf(group, "wim_reading", "station_id")
    _required_int(reading, "--vehicles-per-day")
    _required_float(reading, "--overloaded-share", "--calibration-error-pct", "--uptime-pct")
    _tail_leaves(group, "wim", "station_id", as_of=True, programme=True)


forward_register_add("wim_add", wim.register_station, cents={"renewal_cost_cents": "renewal_cost"})
forward_register_reading("wim_reading", wim.record_survey)
forward_register_tail(
    "wim",
    "station_id",
    wim.list_stations,
    wim.station_assessment,
    wim.wim_attention,
    wim.transition_station,
    as_of=True,
)
forward_programme("wim_programme", wim.renewal_programme)


def add_signal_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "signal")
    add = _add_leaf(group, "signal_add", extra=("--renewal-cost",))
    _choice(add, "--signal-type", signals.SIGNAL_TYPES, required=True)
    _required_int(add, "--aspects", "--design-life-years")
    reading = _reading_leaf(group, "signal_reading", "signal_id")
    _required_int(reading, "--lamp-failures", "--conflict-faults")
    _required_float(reading, "--battery-voltage-v", "--uptime-pct")
    _tail_leaves(group, "signal", "signal_id", as_of=True, programme=True)


forward_register_add(
    "signal_add", signals.register_signal, cents={"renewal_cost_cents": "renewal_cost"}
)
forward_register_reading("signal_reading", signals.record_inspection)
forward_register_tail(
    "signal",
    "signal_id",
    signals.list_signals,
    signals.signal_assessment,
    signals.signal_attention,
    signals.transition_signal,
    as_of=True,
)
forward_programme("signal_programme", signals.renewal_programme)


def add_barrier_machine_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "barrier-machine")
    add = _add_leaf(group, "barrier_machine_add", extra=("--renewal-cost",))
    _choice(add, "--drive-type", barrier_machines.DRIVE_TYPES, required=True)
    _required_float(add, "--boom-length-m")
    _required_int(add, "--design-life-years")
    reading = _reading_leaf(group, "barrier_machine_reading", "machine_id")
    _required_float(reading, "--cycle-seconds", "--motor-current-a", "--skirt-damage-pct")
    _required_int(reading, "--faults")
    _tail_leaves(group, "barrier_machine", "machine_id", as_of=True, programme=True)


forward_register_add(
    "barrier_machine_add",
    barrier_machines.register_machine,
    cents={"renewal_cost_cents": "renewal_cost"},
)
forward_register_reading("barrier_machine_reading", barrier_machines.record_cycle)
forward_register_tail(
    "barrier_machine",
    "machine_id",
    barrier_machines.list_machines,
    barrier_machines.machine_assessment,
    barrier_machines.barrier_attention,
    barrier_machines.transition_machine,
    as_of=True,
)
forward_programme("barrier_machine_programme", barrier_machines.renewal_programme)
