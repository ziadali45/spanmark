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
    algae,
    anchor_test,
    anchorage,
    anode,
    approach,
    approach_slab,
    apron,
    arch,
    ashfall,
    avalanche,
    bank_migration,
    barriers,
    bearings,
    berthing,
    biofouling,
    camber,
    cantilever,
    carbonation,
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
    debris,
    deflection,
    dehumidification,
    deicing,
    distribution,
    downdrag,
    drainage,
    drivability,
    durability,
    dust,
    earthing,
    earthworks,
    elastomeric,
    erosion,
    expansion,
    expansive_clay,
    falsework,
    fish_passage,
    flexure,
    fog,
    formwork,
    foundation,
    frost,
    frp,
    gabion,
    geofoam,
    geometry,
    geotextile,
    groundwater,
    grout,
    guano,
    guide,
    gusset,
    hail,
    hanger,
    hydraulics,
    ice,
    ice_jam,
    icing,
    inlet,
    integral,
    isolation,
    jacking,
    joints,
    landslide,
    launching,
    liftoff,
    lightning,
    liquefaction,
    modular_joint,
    movable,
    navigation,
    nesting,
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
    root_intrusion,
    rope_access,
    saddle,
    sand_drift,
    scour,
    seat,
    shear,
    shuttle,
    signs,
    sinkhole,
    slab,
    snow,
    spectrum,
    stay_vibration,
    stud_fatigue,
    surfacing,
    surge,
    suspension,
    termite,
    thermal,
    tsunami,
    utility_pipe,
    vibration,
    waterproofing,
    weigh_motion,
    wildfire,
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


# Leaf name and assessment; input fields derive from the
# signature at registration, flags are the field names
# dashed, with choice/int fields handled below. A defaulted
# parameter the CLI has always asked for explicitly is
# named in _ALSO_REQUIRED.
_SPECS: tuple[tuple[str, Callable[..., Any]], ...] = (
    ("wind", wind.wind_assessment),
    ("thermal", thermal.thermal_assessment),
    ("ice", ice.ice_assessment),
    ("navigation", navigation.navigation_assessment),
    ("pedestrian", pedestrian.pedestrian_assessment),
    ("seismic", response.seismic_assessment),
    ("freeboard", hydraulics.freeboard_assessment),
    ("durability", durability.remaining_initiation_life),
    ("prestress", prestress.prestress_assessment),
    ("geometry", geometry.geometry_assessment),
    ("lightning", lightning.lightning_assessment),
    ("collision", collision.collision_assessment),
    ("corrosion", corrosion.corrosion_assessment),
    ("concrete", concrete.striking_assessment),
    ("snow", snow.winter_assessment),
    ("spectrum", spectrum.pier_demand_assessment),
    ("waterproofing", waterproofing.membrane_remaining_life_years),
    ("rating", rating_factor.posting_assessment),
    ("slab", slab.wheel_load_assessment),
    ("arch", arch.arch_assessment),
    ("suspension", suspension.cable_assessment),
    ("foundation", foundation.foundation_assessment),
    ("scour", scour.foundation_scour_assessment),
    ("retaining", retaining.wall_stability_assessment),
    ("approach", approach.approach_step_assessment),
    ("expansion", expansion.joint_capacity_assessment),
    ("grout", grout.grout_take_assessment),
    ("anchorage", anchorage.anchorage_assessment),
    ("parapet", parapet.parapet_assessment),
    ("crack", crack.crack_assessment),
    ("shear", shear.shear_assessment),
    ("flexure", flexure.flexure_assessment),
    ("column", column.column_assessment),
    ("deflection", deflection.deflection_assessment),
    ("distribution", distribution.distribution_assessment),
    ("earthworks", earthworks.embankment_assessment),
    ("groundwater", groundwater.buoyancy_assessment),
    ("rockfall", rockfall.fence_assessment),
    ("erosion", erosion.degradation_assessment),
    ("culvert", culvert.culvert_assessment),
    ("elastomeric", elastomeric.elastomeric_assessment),
    ("seat", seat.seat_assessment),
    ("extender", seat.extender_assessment),
    ("falsework", falsework.falsework_assessment),
    ("jacking", jacking.jacking_assessment),
    ("camber", camber.camber_assessment),
    ("launching", launching.launching_assessment),
    ("cofferdam", cofferdam.cofferdam_assessment),
    ("downdrag", downdrag.downdrag_assessment),
    ("stay-vibration", stay_vibration.stay_vibration_assessment),
    ("pile-test", pile_test.pile_test_assessment),
    ("integral", integral.integral_assessment),
    ("riprap", riprap.riprap_assessment),
    ("frp", frp.frp_assessment),
    ("noise", noise.noise_assessment),
    ("overlay", overlay.overlay_assessment),
    ("gusset", gusset.gusset_assessment),
    ("shuttle", shuttle.shuttle_assessment),
    ("inlet", inlet.inlet_assessment),
    ("modular-joint", modular_joint.modular_joint_assessment),
    ("isolation", isolation.isolation_assessment),
    ("berthing", berthing.berthing_assessment),
    ("crane-lift", crane_lift.crane_lift_assessment),
    ("cantilever", cantilever.cantilever_assessment),
    ("anchor-test", anchor_test.anchor_test_assessment),
    ("deicing", deicing.deicing_assessment),
    ("utility-pipe", utility_pipe.utility_pipe_assessment),
    ("fish-passage", fish_passage.fish_passage_assessment),
    ("weigh-motion", weigh_motion.weigh_motion_assessment),
    ("crash-cushion", crash_cushion.crash_cushion_assessment),
    ("work-zone", work_zone.work_zone_assessment),
    ("pump-station", pump_station.pump_station_assessment),
    ("formwork", formwork.formwork_assessment),
    ("gabion", gabion.gabion_assessment),
    ("geotextile", geotextile.geotextile_assessment),
    ("liquefaction", liquefaction.liquefaction_assessment),
    ("restrainer", restrainer.restrainer_assessment),
    ("stud-fatigue", stud_fatigue.stud_fatigue_assessment),
    ("liftoff", liftoff.liftoff_assessment),
    ("pounding", pounding.pounding_assessment),
    ("geofoam", geofoam.geofoam_assessment),
    ("wildlife", wildlife.wildlife_assessment),
    ("earthing", earthing.earthing_assessment),
    ("vibration", vibration.vibration_assessment),
    ("rope-access", rope_access.rope_access_assessment),
    ("containment", containment.containment_assessment),
    ("hanger", hanger.hanger_assessment),
    ("drivability", drivability.drivability_assessment),
    ("approach-slab", approach_slab.approach_slab_assessment),
    ("apron", apron.apron_assessment),
    ("plinth", plinth.plinth_assessment),
    ("saddle", saddle.saddle_assessment),
    ("ratcheting", ratcheting.ratcheting_assessment),
    ("crane-tie", crane_tie.crane_tie_assessment),
    ("anode", anode.anode_assessment),
    ("guide", guide.guide_assessment),
    ("anchor-bolt", plinth.anchor_bolt_assessment),
    ("seismic-stop", guide.seismic_stop_assessment),
    ("filter-layer", apron.filter_layer_assessment),
    ("deviator", saddle.deviator_assessment),
    ("down-conductor", earthing.down_conductor_assessment),
    ("fresh-concrete", vibration.fresh_concrete_assessment),
    ("blast-vent", containment.blast_vent_assessment),
    ("clearance", rope_access.clearance_assessment),
    ("fence", wildlife.fence_assessment),
    ("sliding", geofoam.sliding_assessment),
    ("bumper", pounding.bumper_assessment),
    ("restress", liftoff.restress_assessment),
    ("recentering", isolation.recentering_assessment),
    ("fender-panel", berthing.fender_panel_assessment),
    ("tandem-lift", crane_lift.tandem_lift_assessment),
    ("closure", cantilever.closure_assessment),
    ("lateral-guide", launching.lateral_guide_assessment),
    ("dewatering", cofferdam.dewatering_assessment),
    ("slip-layer", downdrag.slip_layer_assessment),
    ("damper", stay_vibration.damper_assessment),
    ("integrity", pile_test.integrity_assessment),
    ("ratcheting-soil", integral.ratcheting_soil_assessment),
    ("grouted", riprap.grouted_assessment),
    ("frp-fire", frp.fire_assessment),
    ("barrier-wind", noise.barrier_wind_assessment),
    ("preparation", overlay.preparation_assessment),
    ("block-shear", gusset.block_shear_assessment),
    ("convoy", shuttle.convoy_assessment),
    ("clogging", inlet.clogging_assessment),
    ("plough", modular_joint.plough_assessment),
    ("bascule", movable.bascule_assessment),
    ("swing-span", movable.swing_assessment),
    ("vertical-lift", movable.vertical_lift_assessment),
    ("condensation", dehumidification.condensation_assessment),
    ("compaction", earthworks.compaction_assessment),
    ("channel-capacity", hydraulics.channel_capacity_assessment),
    ("aquaplaning", surfacing.aquaplaning_assessment),
    ("buffeting", wind.buffeting_assessment),
    ("crowd-density", pedestrian.crowd_density_assessment),
    ("differential-settlement", foundation.differential_settlement_assessment),
    ("scupper-spacing", drainage.scupper_spacing_assessment),
    ("skid-life", surfacing.skid_life_assessment),
    ("torsion", shear.torsion_assessment),
    ("under-keel", navigation.under_keel_assessment),
    ("working-width", barriers.working_width_assessment),
    ("retroreflectivity", signs.retroreflectivity_assessment),
    ("pot-bearing", bearings.pot_bearing_rotation_assessment),
    ("pile-group", foundation.pile_group_assessment),
    ("joint-seal", joints.seal_assessment),
    ("debris-blockage", debris.blockage_assessment),
    ("debris-clearance", debris.clearance_assessment),
    ("icing", icing.accretion_assessment),
    ("cable-deicing", icing.deicing_assessment),
    ("frost-heave", frost.heave_assessment),
    ("thaw-weakening", frost.thaw_assessment),
    ("storm-surge", surge.deck_inundation_assessment),
    ("wave-uplift", surge.wave_uplift_assessment),
    ("surge-evacuation", surge.evacuation_assessment),
    ("frost-insulation", frost.insulation_assessment),
    ("debris-removal", debris.removal_assessment),
    ("ice-galloping", icing.galloping_assessment),
    ("fog", fog.fog_assessment),
    ("avalanche", avalanche.avalanche_assessment),
    ("biofouling", biofouling.biofouling_assessment),
    ("landslide", landslide.landslide_assessment),
    ("sinkhole", sinkhole.sinkhole_assessment),
    ("wildfire", wildfire.wildfire_assessment),
    ("expansive-clay", expansive_clay.expansive_clay_assessment),
    ("tsunami", tsunami.tsunami_assessment),
    ("hail", hail.hail_assessment),
    ("dust", dust.dust_assessment),
    ("ice-jam", ice_jam.ice_jam_assessment),
    ("termite", termite.termite_assessment),
    ("ashfall", ashfall.ashfall_assessment),
    ("bank-migration", bank_migration.bank_migration_assessment),
    ("algae", algae.algae_assessment),
    ("root-intrusion", root_intrusion.root_intrusion_assessment),
    ("sand-drift", sand_drift.sand_drift_assessment),
    ("nesting", nesting.nesting_assessment),
    ("carbonation", carbonation.carbonation_assessment),
    ("guano", guano.guano_assessment),
)

_ALSO_REQUIRED: dict[str, tuple[str, ...]] = {
    "corrosion": ("faces_exposed",),
    "foundation": ("eccentricity_m",),
    "retaining": ("surcharge_kpa",),
}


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
    "working_width_class": tuple(barriers.WORKING_WIDTH_CLASSES_M),
    "sign_kind": tuple(signs.MIN_RETROREFLECTIVITY),
    "soil": tuple(frost.HEAVE_SHARE),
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
    for name, function in _SPECS:
        leaf = _leaf(group, name, f"calc_{name}")
        int_fields = _int_fields(function)
        for field in _fields(function, *_ALSO_REQUIRED.get(name, ())):
            flag = "--" + field.replace("_", "-")
            if field in _CHOICE_FIELDS:
                _choice(leaf, flag, _CHOICE_FIELDS[field], required=True)
            elif field in int_fields:
                _required_int(leaf, flag)
            else:
                _required_float(leaf, flag)


for _name, _function in _SPECS:
    forward_calc(f"calc_{_name}", _function, *_fields(_function, *_ALSO_REQUIRED.get(_name, ())))
