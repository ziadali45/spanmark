"""CLI screening calculations over stated inputs, not stored rows.

One spec table drives both the parser leaves and the forwards,
so a field cannot be declared in one place and forgotten in
the other. The calculations and their thresholds live in the
domain modules, so the same screening runs from code or shell.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

from spanmark import (
    anchor_test,
    anchorage,
    anode,
    approach,
    approach_slab,
    apron,
    arch,
    barriers,
    berthing,
    camber,
    cantilever,
    cofferdam,
    collision,
    column,
    concrete,
    containment,
    corrosion,
    crack,
    crane_lift,
    crane_tie,
    crash_cushion,
    culvert,
    deflection,
    deicing,
    distribution,
    downdrag,
    drivability,
    durability,
    earthing,
    earthworks,
    elastomeric,
    erosion,
    expansion,
    falsework,
    fish_passage,
    flexure,
    formwork,
    foundation,
    frp,
    gabion,
    geofoam,
    geometry,
    geotextile,
    groundwater,
    grout,
    guide,
    gusset,
    hanger,
    hydraulics,
    ice,
    inlet,
    integral,
    isolation,
    jacking,
    launching,
    liftoff,
    lightning,
    liquefaction,
    modular_joint,
    navigation,
    noise,
    overlay,
    parapet,
    pedestrian,
    pile_test,
    plinth,
    pounding,
    prestress,
    pump_station,
    ratcheting,
    rating_factor,
    response,
    restrainer,
    retaining,
    riprap,
    rockfall,
    rope_access,
    saddle,
    scour,
    seat,
    shear,
    shuttle,
    slab,
    snow,
    spectrum,
    stay_vibration,
    stud_fatigue,
    suspension,
    thermal,
    utility_pipe,
    vibration,
    waterproofing,
    weigh_motion,
    wildlife,
    wind,
    work_zone,
)
from spanmark.cli import (
    Subparsers,
    _choice,
    _group,
    _leaf,
    _required_float,
    _required_int,
    forward_calc,
)


def _fields(function: Callable[..., Any], *also_required: str) -> tuple[str, ...]:
    """Input fields of an assessment, from its own signature.

    Required parameters become required flags in signature
    order; a defaulted parameter joins them only when named
    in also_required, where the CLI has always asked for it
    explicitly. The signature is the single statement of the
    inputs, so parser and forward cannot drift apart.
    """
    return tuple(
        parameter.name
        for parameter in inspect.signature(function).parameters.values()
        if parameter.default is inspect.Parameter.empty or parameter.name in also_required
    )


# Leaf name, assessment, input fields in order; flags are the
# field names dashed, with choice/int fields handled below.
_SPECS: tuple[tuple[str, Callable[..., Any], tuple[str, ...]], ...] = (
    ("wind", wind.wind_assessment, _fields(wind.wind_assessment)),
    ("thermal", thermal.thermal_assessment, _fields(thermal.thermal_assessment)),
    ("ice", ice.ice_assessment, _fields(ice.ice_assessment)),
    ("navigation", navigation.navigation_assessment, _fields(navigation.navigation_assessment)),
    ("pedestrian", pedestrian.pedestrian_assessment, _fields(pedestrian.pedestrian_assessment)),
    ("seismic", response.seismic_assessment, _fields(response.seismic_assessment)),
    ("freeboard", hydraulics.freeboard_assessment, _fields(hydraulics.freeboard_assessment)),
    (
        "durability",
        durability.remaining_initiation_life,
        _fields(durability.remaining_initiation_life),
    ),
    ("prestress", prestress.prestress_assessment, _fields(prestress.prestress_assessment)),
    ("geometry", geometry.geometry_assessment, _fields(geometry.geometry_assessment)),
    ("lightning", lightning.lightning_assessment, _fields(lightning.lightning_assessment)),
    ("collision", collision.collision_assessment, _fields(collision.collision_assessment)),
    (
        "corrosion",
        corrosion.corrosion_assessment,
        _fields(corrosion.corrosion_assessment, "faces_exposed"),
    ),
    ("concrete", concrete.striking_assessment, _fields(concrete.striking_assessment)),
    ("snow", snow.winter_assessment, _fields(snow.winter_assessment)),
    ("spectrum", spectrum.pier_demand_assessment, _fields(spectrum.pier_demand_assessment)),
    (
        "waterproofing",
        waterproofing.membrane_remaining_life_years,
        _fields(waterproofing.membrane_remaining_life_years),
    ),
    ("rating", rating_factor.posting_assessment, _fields(rating_factor.posting_assessment)),
    ("slab", slab.wheel_load_assessment, _fields(slab.wheel_load_assessment)),
    ("arch", arch.arch_assessment, _fields(arch.arch_assessment)),
    ("suspension", suspension.cable_assessment, _fields(suspension.cable_assessment)),
    (
        "foundation",
        foundation.foundation_assessment,
        _fields(foundation.foundation_assessment, "eccentricity_m"),
    ),
    ("scour", scour.foundation_scour_assessment, _fields(scour.foundation_scour_assessment)),
    (
        "retaining",
        retaining.wall_stability_assessment,
        _fields(retaining.wall_stability_assessment, "surcharge_kpa"),
    ),
    ("approach", approach.approach_step_assessment, _fields(approach.approach_step_assessment)),
    (
        "expansion",
        expansion.joint_capacity_assessment,
        _fields(expansion.joint_capacity_assessment),
    ),
    ("grout", grout.grout_take_assessment, _fields(grout.grout_take_assessment)),
    ("anchorage", anchorage.anchorage_assessment, _fields(anchorage.anchorage_assessment)),
    ("parapet", parapet.parapet_assessment, _fields(parapet.parapet_assessment)),
    ("crack", crack.crack_assessment, _fields(crack.crack_assessment)),
    ("shear", shear.shear_assessment, _fields(shear.shear_assessment)),
    ("flexure", flexure.flexure_assessment, _fields(flexure.flexure_assessment)),
    ("column", column.column_assessment, _fields(column.column_assessment)),
    ("deflection", deflection.deflection_assessment, _fields(deflection.deflection_assessment)),
    (
        "distribution",
        distribution.distribution_assessment,
        _fields(distribution.distribution_assessment),
    ),
    ("earthworks", earthworks.embankment_assessment, _fields(earthworks.embankment_assessment)),
    ("groundwater", groundwater.buoyancy_assessment, _fields(groundwater.buoyancy_assessment)),
    ("rockfall", rockfall.fence_assessment, _fields(rockfall.fence_assessment)),
    ("erosion", erosion.degradation_assessment, _fields(erosion.degradation_assessment)),
    ("culvert", culvert.culvert_assessment, _fields(culvert.culvert_assessment)),
    (
        "elastomeric",
        elastomeric.elastomeric_assessment,
        _fields(elastomeric.elastomeric_assessment),
    ),
    ("seat", seat.seat_assessment, _fields(seat.seat_assessment)),
    ("falsework", falsework.falsework_assessment, _fields(falsework.falsework_assessment)),
    ("jacking", jacking.jacking_assessment, _fields(jacking.jacking_assessment)),
    ("camber", camber.camber_assessment, _fields(camber.camber_assessment)),
    ("launching", launching.launching_assessment, _fields(launching.launching_assessment)),
    ("cofferdam", cofferdam.cofferdam_assessment, _fields(cofferdam.cofferdam_assessment)),
    ("downdrag", downdrag.downdrag_assessment, _fields(downdrag.downdrag_assessment)),
    (
        "stay-vibration",
        stay_vibration.stay_vibration_assessment,
        _fields(stay_vibration.stay_vibration_assessment),
    ),
    ("pile-test", pile_test.pile_test_assessment, _fields(pile_test.pile_test_assessment)),
    ("integral", integral.integral_assessment, _fields(integral.integral_assessment)),
    ("riprap", riprap.riprap_assessment, _fields(riprap.riprap_assessment)),
    ("frp", frp.frp_assessment, _fields(frp.frp_assessment)),
    ("noise", noise.noise_assessment, _fields(noise.noise_assessment)),
    ("overlay", overlay.overlay_assessment, _fields(overlay.overlay_assessment)),
    ("gusset", gusset.gusset_assessment, _fields(gusset.gusset_assessment)),
    ("shuttle", shuttle.shuttle_assessment, _fields(shuttle.shuttle_assessment)),
    ("inlet", inlet.inlet_assessment, _fields(inlet.inlet_assessment)),
    (
        "modular-joint",
        modular_joint.modular_joint_assessment,
        _fields(modular_joint.modular_joint_assessment),
    ),
    ("isolation", isolation.isolation_assessment, _fields(isolation.isolation_assessment)),
    ("berthing", berthing.berthing_assessment, _fields(berthing.berthing_assessment)),
    ("crane-lift", crane_lift.crane_lift_assessment, _fields(crane_lift.crane_lift_assessment)),
    ("cantilever", cantilever.cantilever_assessment, _fields(cantilever.cantilever_assessment)),
    (
        "anchor-test",
        anchor_test.anchor_test_assessment,
        _fields(anchor_test.anchor_test_assessment),
    ),
    ("deicing", deicing.deicing_assessment, _fields(deicing.deicing_assessment)),
    (
        "utility-pipe",
        utility_pipe.utility_pipe_assessment,
        _fields(utility_pipe.utility_pipe_assessment),
    ),
    (
        "fish-passage",
        fish_passage.fish_passage_assessment,
        _fields(fish_passage.fish_passage_assessment),
    ),
    (
        "weigh-motion",
        weigh_motion.weigh_motion_assessment,
        _fields(weigh_motion.weigh_motion_assessment),
    ),
    (
        "crash-cushion",
        crash_cushion.crash_cushion_assessment,
        _fields(crash_cushion.crash_cushion_assessment),
    ),
    ("work-zone", work_zone.work_zone_assessment, _fields(work_zone.work_zone_assessment)),
    (
        "pump-station",
        pump_station.pump_station_assessment,
        _fields(pump_station.pump_station_assessment),
    ),
    ("formwork", formwork.formwork_assessment, _fields(formwork.formwork_assessment)),
    ("gabion", gabion.gabion_assessment, _fields(gabion.gabion_assessment)),
    (
        "geotextile",
        geotextile.geotextile_assessment,
        _fields(geotextile.geotextile_assessment),
    ),
    (
        "liquefaction",
        liquefaction.liquefaction_assessment,
        _fields(liquefaction.liquefaction_assessment),
    ),
    (
        "restrainer",
        restrainer.restrainer_assessment,
        _fields(restrainer.restrainer_assessment),
    ),
    (
        "stud-fatigue",
        stud_fatigue.stud_fatigue_assessment,
        _fields(stud_fatigue.stud_fatigue_assessment),
    ),
    ("liftoff", liftoff.liftoff_assessment, _fields(liftoff.liftoff_assessment)),
    ("pounding", pounding.pounding_assessment, _fields(pounding.pounding_assessment)),
    ("geofoam", geofoam.geofoam_assessment, _fields(geofoam.geofoam_assessment)),
    ("wildlife", wildlife.wildlife_assessment, _fields(wildlife.wildlife_assessment)),
    ("earthing", earthing.earthing_assessment, _fields(earthing.earthing_assessment)),
    ("vibration", vibration.vibration_assessment, _fields(vibration.vibration_assessment)),
    (
        "rope-access",
        rope_access.rope_access_assessment,
        _fields(rope_access.rope_access_assessment),
    ),
    (
        "containment",
        containment.containment_assessment,
        _fields(containment.containment_assessment),
    ),
    ("hanger", hanger.hanger_assessment, _fields(hanger.hanger_assessment)),
    (
        "drivability",
        drivability.drivability_assessment,
        _fields(drivability.drivability_assessment),
    ),
    (
        "approach-slab",
        approach_slab.approach_slab_assessment,
        _fields(approach_slab.approach_slab_assessment),
    ),
    ("apron", apron.apron_assessment, _fields(apron.apron_assessment)),
    ("plinth", plinth.plinth_assessment, _fields(plinth.plinth_assessment)),
    ("saddle", saddle.saddle_assessment, _fields(saddle.saddle_assessment)),
    (
        "ratcheting",
        ratcheting.ratcheting_assessment,
        _fields(ratcheting.ratcheting_assessment),
    ),
    ("crane-tie", crane_tie.crane_tie_assessment, _fields(crane_tie.crane_tie_assessment)),
    ("anode", anode.anode_assessment, _fields(anode.anode_assessment)),
    ("guide", guide.guide_assessment, _fields(guide.guide_assessment)),
    (
        "anchor-bolt",
        plinth.anchor_bolt_assessment,
        _fields(plinth.anchor_bolt_assessment),
    ),
    (
        "seismic-stop",
        guide.seismic_stop_assessment,
        _fields(guide.seismic_stop_assessment),
    ),
    (
        "filter-layer",
        apron.filter_layer_assessment,
        _fields(apron.filter_layer_assessment),
    ),
    ("deviator", saddle.deviator_assessment, _fields(saddle.deviator_assessment)),
    (
        "down-conductor",
        earthing.down_conductor_assessment,
        _fields(earthing.down_conductor_assessment),
    ),
    (
        "fresh-concrete",
        vibration.fresh_concrete_assessment,
        _fields(vibration.fresh_concrete_assessment),
    ),
    (
        "blast-vent",
        containment.blast_vent_assessment,
        _fields(containment.blast_vent_assessment),
    ),
    (
        "clearance",
        rope_access.clearance_assessment,
        _fields(rope_access.clearance_assessment),
    ),
    ("fence", wildlife.fence_assessment, _fields(wildlife.fence_assessment)),
    ("sliding", geofoam.sliding_assessment, _fields(geofoam.sliding_assessment)),
    ("bumper", pounding.bumper_assessment, _fields(pounding.bumper_assessment)),
    ("restress", liftoff.restress_assessment, _fields(liftoff.restress_assessment)),
    (
        "recentering",
        isolation.recentering_assessment,
        _fields(isolation.recentering_assessment),
    ),
)


# Fields whose value is a choice from a domain table;
# whole-unit fields are read from the assessment's own
# int annotations, and everything else is a float.
_CHOICE_FIELDS = {
    "material": tuple(thermal.EXPANSION_PER_C),
    "installed_containment": barriers.CONTAINMENT,
    "environment": tuple(corrosion.FIRST_YEAR_LOSS_UM),
    "membrane_class": tuple(waterproofing.MEMBRANE_LIFE_YEARS),
    "use": tuple(parapet.MINIMUM_HEIGHT_M),
    "exposure": tuple(crack.CRACK_LIMIT_MM),
}


def _int_fields(function: Callable[..., Any]) -> frozenset[str]:
    """Parameters the assessment itself counts in whole units."""
    return frozenset(
        parameter.name
        for parameter in inspect.signature(function).parameters.values()
        if parameter.annotation == "int"
    )


def add_calc_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "calc")
    for name, function, fields in _SPECS:
        leaf = _leaf(group, name, f"calc_{name}")
        int_fields = _int_fields(function)
        for field in fields:
            flag = "--" + field.replace("_", "-")
            if field in _CHOICE_FIELDS:
                _choice(leaf, flag, _CHOICE_FIELDS[field], required=True)
            elif field in int_fields:
                _required_int(leaf, flag)
            else:
                _required_float(leaf, flag)


for _name, _function, _spec_fields in _SPECS:
    forward_calc(f"calc_{_name}", _function, *_spec_fields)
