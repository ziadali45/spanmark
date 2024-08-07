"""Component-register rows for the demonstration network.

Each group seeds one register entry plus its first reading through
the same domain creators real data uses, and returns the codes in
register order so the caller can report exactly what was seeded.
The seed values are deliberately ordinary: one healthy-ish entry
per register, measured on the demo inspection day. The shared seed
context (store, actor, bridge, measurement day and inspector) is
bound once per creator with ``functools.partial`` so each call
site states only the values that make that entry itself.
"""

from __future__ import annotations

from functools import partial

from spanmark import barriers, bearings, coatings, drainage, joints
from spanmark.store import Store

MEASURED_ON = "2026-01-20"
MEASURED_BY = "demo-inspector"


def seed_deck_components(store: Store, actor: str, bridge_id: int) -> list[str]:
    """Joint, bearing, coating, drainage, and barrier on the river bridge."""
    joint = partial(joints.register_joint, store, actor=actor, bridge_id=bridge_id)(
        code="J-DEMO-1",
        location="west abutment",
        joint_type="strip_seal",
        movement_capacity_mm=80.0,
        installed_on="2015-06-01",
        condition=7,
    )
    partial(
        joints.record_reading,
        store,
        actor=actor,
        measured_on=MEASURED_ON,
        measured_by=MEASURED_BY,
    )(joint_id=int(joint["id"]), gap_mm=42.0, temperature_c=8.0)
    bearing = partial(bearings.register_bearing, store, actor=actor, bridge_id=bridge_id)(
        code="B-DEMO-1",
        location="pier 1",
        bearing_type="pot",
        installed_on="2005-04-01",
        design_life_years=30,
        vertical_capacity_kn=6500.0,
        condition=6,
    )
    partial(
        bearings.record_offset,
        store,
        actor=actor,
        measured_on=MEASURED_ON,
        measured_by=MEASURED_BY,
    )(bearing_id=int(bearing["id"]), offset_mm=9.0, rotation_mrad=1.5)
    coating = partial(coatings.register_coating, store, actor=actor, bridge_id=bridge_id)(
        code="C-DEMO-1",
        zone="girder webs",
        system="zinc_rich_epoxy",
        applied_on="2012-09-01",
        expected_life_years=20,
        area_m2=840.0,
        dry_film_um=240,
        condition=6,
    )
    partial(
        coatings.record_breakdown,
        store,
        actor=actor,
        measured_on=MEASURED_ON,
        measured_by=MEASURED_BY,
    )(coating_id=int(coating["id"]), breakdown_pct=2.5)
    gully = partial(drainage.register_drainage, store, actor=actor, bridge_id=bridge_id)(
        code="D-DEMO-1",
        kind="gully",
        location="deck chainage 30",
        catchment_m2=420.0,
        runoff_coefficient=0.9,
        capacity_l_s=9.0,
        installed_on="2015-06-01",
        condition=7,
    )
    partial(
        drainage.record_blockage,
        store,
        actor=actor,
        measured_on=MEASURED_ON,
        measured_by=MEASURED_BY,
    )(drainage_id=int(gully["id"]), blockage_pct=15.0)
    barrier = partial(barriers.register_barrier, store, actor=actor, bridge_id=bridge_id)(
        code="P-DEMO-1",
        side="north",
        barrier_type="steel_beam",
        containment="H1",
        length_m=120.0,
        height_m=0.75,
        installed_on="2015-06-01",
        condition=8,
    )
    return [joint["code"], bearing["code"], coating["code"], gully["code"], barrier["code"]]
