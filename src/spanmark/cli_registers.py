"""CLI commands for deck component registers.

Joints, bearings, coatings, and drainage sit on or under the deck
surface; structural registers live in cli_structural. Each group
is a thin parse-and-delegate surface over its domain module;
derivations stay in the domain layer.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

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
)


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
    cost_flag: str | None = "--renewal-cost",
    place: str | None = "--location",
    dated: str = "--installed-on",
    statuses: tuple[str, ...] | None = None,
    as_of: bool = True,
    attention: bool = True,
    programme: bool = True,
) -> Subparsers:
    """One dated register group: add, reading, and tail leaves.

    Dated registers share one CLI shape; each states only its
    flags, and the forwards bind the same shape to its domain
    functions. Registers that name their place or day
    differently, carry no renewal cost, or lack an attention
    or programme view state that difference here.
    """
    group = _group(subparsers, group_name)
    extra = (cost_flag,) if cost_flag else ()
    add = _add_leaf(group, f"{prefix}_add", place=place, dated=dated, extra=extra)
    _choice(add, choice_flag, choice_values, required=True)
    if add_floats:
        _required_float(add, *add_floats)
    if add_ints:
        _required_int(add, *add_ints)
    reading = _reading_leaf(group, f"{prefix}_reading", id_name)
    if reading_floats:
        _required_float(reading, *reading_floats)
    if reading_ints:
        _required_int(reading, *reading_ints)
    if statuses is None:
        _tail_leaves(group, prefix, id_name, as_of=as_of, attention=attention, programme=programme)
    else:
        _tail_leaves(
            group,
            prefix,
            id_name,
            statuses,
            as_of=as_of,
            attention=attention,
            programme=programme,
        )
    return group


def dated_group(
    subparsers: Subparsers,
    name: str,
    id_name: str,
    choice_flag: str,
    choice_values: tuple[str, ...],
    add_floats: tuple[str, ...],
    add_ints: tuple[str, ...],
    reading_floats: tuple[str, ...],
    *,
    reading_ints: tuple[str, ...] = (),
    cost_flag: str | None = "--renewal-cost",
    place: str | None = "--location",
    dated: str = "--installed-on",
    statuses: tuple[str, ...] | None = None,
    as_of: bool = True,
    attention: bool = True,
    programme: bool = True,
) -> Subparsers:
    """A dated register group whose name is also its prefix.

    Most registers name their command group and command prefix
    alike; stating the name once keeps each group definition to
    the flags that actually differ between registers.
    """
    return _dated_register_group(
        subparsers,
        group_name=name,
        prefix=name,
        id_name=id_name,
        choice_flag=choice_flag,
        choice_values=choice_values,
        add_floats=add_floats,
        add_ints=add_ints,
        reading_floats=reading_floats,
        reading_ints=reading_ints,
        cost_flag=cost_flag,
        place=place,
        dated=dated,
        statuses=statuses,
        as_of=as_of,
        attention=attention,
        programme=programme,
    )


def _forward_dated_register(
    prefix: str,
    id_name: str,
    register: Callable[..., Any],
    record: Callable[..., Any],
    list_entries: Callable[..., Any],
    assess: Callable[..., Any],
    attention: Callable[..., Any] | None,
    transition: Callable[..., Any],
    renewal: Callable[..., Any] | None = None,
    cents: dict[str, str] | None = None,
    as_of: bool = True,
    **renames: str,
) -> None:
    """Bind one dated register group's commands to its functions."""
    if cents is None:
        cents = {"renewal_cost_cents": "renewal_cost"} if renewal is not None else {}
    forward_register_add(f"{prefix}_add", register, cents=cents, **renames)
    forward_register_reading(f"{prefix}_reading", record)
    dated = ("as_of",) if as_of else ()
    forward(f"{prefix}_list", list_entries, ".bridge_id")
    forward(f"{prefix}_assess", assess, f".{id_name}", *dated)
    if attention is not None:
        forward(f"{prefix}_attention", attention, *dated)
    forward(f"{prefix}_status", transition, "actor", id_name, "status")
    if renewal is not None:
        forward_programme(f"{prefix}_programme", renewal)


def add_joint_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="joint",
        prefix="joint",
        id_name="joint_id",
        choice_flag="--type",
        choice_values=joints.JOINT_TYPES,
        add_floats=("--capacity-mm",),
        add_ints=(),
        reading_floats=("--gap-mm", "--temperature-c"),
        cost_flag=None,
        statuses=joints.JOINT_STATUSES,
        programme=False,
    )


_forward_dated_register(
    "joint",
    "joint_id",
    joints.register_joint,
    joints.record_reading,
    joints.list_joints,
    joints.joint_assessment,
    joints.joints_needing_attention,
    joints.transition_joint,
    joint_type="type",
    movement_capacity_mm="capacity_mm",
)


def add_bearing_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="bearing",
        prefix="bearing",
        id_name="bearing_id",
        choice_flag="--type",
        choice_values=bearings.BEARING_TYPES,
        add_floats=("--vertical-capacity-kn",),
        add_ints=("--design-life-years",),
        reading_floats=("--offset-mm", "--rotation-mrad"),
        cost_flag=None,
        attention=False,
    )


_forward_dated_register(
    "bearing",
    "bearing_id",
    bearings.register_bearing,
    bearings.record_offset,
    bearings.list_bearings,
    bearings.bearing_assessment,
    None,
    bearings.transition_bearing,
    bearings.replacement_programme,
    cents={},
    bearing_type="type",
)


def add_coating_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="coating",
        prefix="coating",
        id_name="coating_id",
        choice_flag="--system",
        choice_values=coatings.COATING_SYSTEMS,
        add_floats=("--area-m2",),
        add_ints=("--expected-life-years", "--dry-film-um"),
        reading_floats=("--breakdown-pct",),
        cost_flag=None,
        place="--zone",
        dated="--applied-on",
        attention=False,
    )


_forward_dated_register(
    "coating",
    "coating_id",
    coatings.register_coating,
    coatings.record_breakdown,
    coatings.list_coatings,
    coatings.coating_assessment,
    None,
    coatings.transition_coating,
    coatings.recoat_programme,
    cents={},
)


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
    _dated_leaf(group, "health", "component_health")


forward("component_attention", components.component_attention, "as_of")
forward("component_risk", components.bridge_component_risk, "as_of")
forward_programme("component_cashflow", components.renewal_cashflow)
forward("component_trend", trends.component_trend, ".register", ".component_id")
forward_programme("component_crossings", trends.fleet_crossings)
forward("component_channel", components.channel_readiness, ".bridge_id", "as_of")
forward("component_channels", components.fleet_channel_readiness, "as_of")
forward("component_health", components.register_health_summary, "as_of")


def add_drainage_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="drainage",
        prefix="drainage",
        id_name="drainage_id",
        choice_flag="--kind",
        choice_values=drainage.DRAINAGE_KINDS,
        add_floats=("--catchment-m2", "--runoff-coefficient", "--capacity-l-s"),
        add_ints=(),
        reading_floats=("--blockage-pct",),
        cost_flag=None,
        as_of=False,
        programme=False,
    )


_forward_dated_register(
    "drainage",
    "drainage_id",
    drainage.register_drainage,
    drainage.record_blockage,
    drainage.list_drainage,
    drainage.drainage_assessment,
    drainage.drainage_attention,
    drainage.transition_drainage,
    as_of=False,
)


def add_cathodic_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="cathodic",
        prefix="cathodic",
        id_name="system_id",
        choice_flag="--type",
        choice_values=cathodic.SYSTEM_TYPES,
        add_floats=("--protected-area-m2", "--design-current-a"),
        add_ints=("--anode-life-years",),
        reading_floats=("--potential-mv", "--current-a"),
        cost_flag=None,
        place="--zone",
    )


_forward_dated_register(
    "cathodic",
    "system_id",
    cathodic.register_system,
    cathodic.record_potential,
    cathodic.list_systems,
    cathodic.system_assessment,
    cathodic.cathodic_attention,
    cathodic.transition_system,
    cathodic.anode_renewal_programme,
    cents={},
    system_type="type",
)


def add_surfacing_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="surfacing",
        prefix="surfacing",
        id_name="layer_id",
        choice_flag="--type",
        choice_values=surfacing.SURFACE_TYPES,
        add_floats=("--area-m2", "--thickness-mm", "--required-skid"),
        add_ints=("--design-life-years",),
        reading_floats=("--skid-resistance", "--rut-depth-mm", "--delamination-pct"),
        cost_flag=None,
        dated="--laid-on",
    )


_forward_dated_register(
    "surfacing",
    "layer_id",
    surfacing.register_layer,
    surfacing.record_survey,
    surfacing.list_layers,
    surfacing.layer_assessment,
    surfacing.surfacing_attention,
    surfacing.transition_layer,
    surfacing.resurfacing_programme,
    cents={},
    surface_type="type",
)


def add_sensor_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="sensor",
        prefix="sensor",
        id_name="sensor_id",
        choice_flag="--type",
        choice_values=sensors.SENSOR_TYPES,
        add_floats=("--sampling-hz",),
        add_ints=("--calibration-interval-months",),
        reading_floats=("--battery-pct", "--completeness-pct", "--drift-pct"),
        cost_flag="--last-calibrated-on",
        programme=False,
    )


_forward_dated_register(
    "sensor",
    "sensor_id",
    sensors.register_sensor,
    sensors.record_health,
    sensors.list_sensors,
    sensors.sensor_assessment,
    sensors.sensor_attention,
    sensors.transition_sensor,
    sensor_type="type",
)


def add_lighting_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="lighting",
        prefix="lighting",
        id_name="unit_id",
        choice_flag="--type",
        choice_values=lighting.LAMP_TYPES,
        add_floats=("--column-height-m", "--required-lux"),
        add_ints=("--wattage-w", "--design-life-years"),
        reading_floats=("--average-lux", "--minimum-lux"),
        reading_ints=("--outages",),
        cost_flag="--relamp-cost",
    )


_forward_dated_register(
    "lighting",
    "unit_id",
    lighting.register_unit,
    lighting.record_survey,
    lighting.list_units,
    lighting.unit_assessment,
    lighting.lighting_attention,
    lighting.transition_unit,
    lighting.relamp_programme,
    cents={"relamp_cost_cents": "relamp_cost"},
    lamp_type="type",
)


def add_dehumidification_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="dehumidification",
        prefix="dehumidification",
        id_name="system_id",
        choice_flag="--space",
        choice_values=dehumidification.PROTECTED_SPACES,
        add_floats=("--capacity-kg-day", "--target-rh-pct"),
        add_ints=("--design-life-years",),
        reading_floats=("--relative-humidity-pct", "--temperature-c", "--downtime-hours"),
    )


_forward_dated_register(
    "dehumidification",
    "system_id",
    dehumidification.register_system,
    dehumidification.record_climate,
    dehumidification.list_systems,
    dehumidification.system_assessment,
    dehumidification.dehumidification_attention,
    dehumidification.transition_system,
    dehumidification.renewal_programme,
    protected_space="space",
)


def add_access_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="access",
        prefix="access",
        id_name="unit_id",
        choice_flag="--unit-type",
        choice_values=access.UNIT_TYPES,
        add_floats=("--rated-load-kg", "--reach-m"),
        add_ints=("--design-life-years",),
        reading_floats=("--load-test-kg", "--deflection-mm", "--corrosion-pct"),
    )


_forward_dated_register(
    "access",
    "unit_id",
    access.register_unit,
    access.record_proof,
    access.list_units,
    access.unit_assessment,
    access.access_attention,
    access.transition_unit,
    access.renewal_programme,
)


def add_machinery_commands(subparsers: Subparsers) -> None:
    group = _dated_register_group(
        subparsers,
        group_name="machinery",
        prefix="machinery",
        id_name="unit_id",
        choice_flag="--unit-type",
        choice_values=machinery.UNIT_TYPES,
        add_floats=("--rated-torque-knm", "--rated-power-kw", "--rated-current-a"),
        add_ints=("--design-life-years",),
        reading_floats=(
            "--current-a",
            "--vibration-mm-s",
            "--oil-temperature-c",
            "--operating-hours",
        ),
    )
    readiness = _dated_leaf(group, "readiness", "machinery_readiness")
    _ids(readiness, "bridge_id")


_forward_dated_register(
    "machinery",
    "unit_id",
    machinery.register_unit,
    machinery.record_health,
    machinery.list_units,
    machinery.unit_assessment,
    machinery.machinery_attention,
    machinery.transition_unit,
    machinery.renewal_programme,
)
forward("machinery_readiness", machinery.opening_readiness, ".bridge_id", "as_of")


def add_navmark_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="navmark",
        prefix="navmark",
        id_name="unit_id",
        choice_flag="--mark-type",
        choice_values=navmarks.MARK_TYPES,
        add_floats=("--required-range-nm", "--lamp-watts", "--battery-capacity-ah"),
        add_ints=("--design-life-years",),
        reading_floats=(
            "--visible-range-nm",
            "--battery-voltage-v",
            "--lamp-current-a",
            "--outage-hours",
        ),
    )


_forward_dated_register(
    "navmark",
    "unit_id",
    navmarks.register_mark,
    navmarks.record_observation,
    navmarks.list_marks,
    navmarks.mark_assessment,
    navmarks.navmark_attention,
    navmarks.transition_mark,
    navmarks.renewal_programme,
)


def add_tide_commands(subparsers: Subparsers) -> None:
    group = _dated_register_group(
        subparsers,
        group_name="tide",
        prefix="tide",
        id_name="gauge_id",
        choice_flag="--gauge-type",
        choice_values=tide_gauges.GAUGE_TYPES,
        add_floats=("--datum-offset-m", "--alert-level-m"),
        add_ints=("--design-life-years",),
        reading_floats=(
            "--water-level-m",
            "--rate-of-rise-m-h",
            "--battery-voltage-v",
            "--signal-pct",
        ),
    )
    flood = _dated_leaf(group, "flood", "tide_flood")
    _ids(flood, "bridge_id")
    _dated_leaf(group, "fleet", "tide_fleet")


_forward_dated_register(
    "tide",
    "gauge_id",
    tide_gauges.register_gauge,
    tide_gauges.record_level,
    tide_gauges.list_gauges,
    tide_gauges.gauge_assessment,
    tide_gauges.tide_attention,
    tide_gauges.transition_gauge,
    tide_gauges.renewal_programme,
)
forward("tide_flood", tide_gauges.flood_readiness, ".bridge_id", "as_of")
forward("tide_fleet", tide_gauges.fleet_flood_readiness, "as_of")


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


_forward_dated_register(
    "pump",
    "pump_id",
    pumps.register_pump,
    pumps.record_run,
    pumps.list_pumps,
    pumps.pump_assessment,
    pumps.pump_attention,
    pumps.transition_pump,
    pumps.renewal_programme,
)
forward("pump_readiness", pumps.station_readiness, ".bridge_id", "as_of")
forward("pump_fleet", pumps.fleet_station_readiness, "as_of")


def add_generator_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="generator",
        prefix="generator",
        id_name="generator_id",
        choice_flag="--fuel-type",
        choice_values=generators.FUEL_TYPES,
        add_floats=("--rated-kw", "--tank-litres"),
        add_ints=("--design-life-years",),
        reading_floats=("--load-kw", "--fuel-litres", "--battery-voltage-v", "--run-hours"),
        reading_ints=("--starts-failed",),
    )


_forward_dated_register(
    "generator",
    "generator_id",
    generators.register_generator,
    generators.record_test_run,
    generators.list_generators,
    generators.generator_assessment,
    generators.generator_attention,
    generators.transition_generator,
    generators.renewal_programme,
)


def add_wim_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="wim",
        prefix="wim",
        id_name="station_id",
        choice_flag="--sensor-type",
        choice_values=wim.SENSOR_TYPES,
        add_floats=(),
        add_ints=("--lanes", "--design-life-years"),
        reading_floats=("--overloaded-share", "--calibration-error-pct", "--uptime-pct"),
        reading_ints=("--vehicles-per-day",),
    )


_forward_dated_register(
    "wim",
    "station_id",
    wim.register_station,
    wim.record_survey,
    wim.list_stations,
    wim.station_assessment,
    wim.wim_attention,
    wim.transition_station,
    wim.renewal_programme,
)


def add_signal_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="signal",
        prefix="signal",
        id_name="signal_id",
        choice_flag="--signal-type",
        choice_values=signals.SIGNAL_TYPES,
        add_floats=(),
        add_ints=("--aspects", "--design-life-years"),
        reading_floats=("--battery-voltage-v", "--uptime-pct"),
        reading_ints=("--lamp-failures", "--conflict-faults"),
    )


_forward_dated_register(
    "signal",
    "signal_id",
    signals.register_signal,
    signals.record_inspection,
    signals.list_signals,
    signals.signal_assessment,
    signals.signal_attention,
    signals.transition_signal,
    signals.renewal_programme,
)


def add_barrier_machine_commands(subparsers: Subparsers) -> None:
    _dated_register_group(
        subparsers,
        group_name="barrier-machine",
        prefix="barrier_machine",
        id_name="machine_id",
        choice_flag="--drive-type",
        choice_values=barrier_machines.DRIVE_TYPES,
        add_floats=("--boom-length-m",),
        add_ints=("--design-life-years",),
        reading_floats=("--cycle-seconds", "--motor-current-a", "--skirt-damage-pct"),
        reading_ints=("--faults",),
    )


_forward_dated_register(
    "barrier_machine",
    "machine_id",
    barrier_machines.register_machine,
    barrier_machines.record_cycle,
    barrier_machines.list_machines,
    barrier_machines.machine_assessment,
    barrier_machines.barrier_attention,
    barrier_machines.transition_machine,
    barrier_machines.renewal_programme,
)
