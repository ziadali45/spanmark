from __future__ import annotations

import pytest

from spanmark import bearings
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _bearing(
    store: Store, bridge_id: int, code: str = "B-1", installed_on: str = "2000-06-15"
) -> dict[str, object]:
    return bearings.register_bearing(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        location="pier 2 north",
        bearing_type="pot",
        installed_on=installed_on,
        design_life_years=25,
        vertical_capacity_kn=4500.0,
        condition=6,
    )


def test_replacement_due_uses_calendar_years() -> None:
    assert bearings.replacement_due_on("2000-06-15", 25) == "2025-06-15"
    assert bearings.replacement_due_on("2000-02-29", 25) == "2025-02-28"


def test_bearing_assessment_states(store: Store) -> None:
    bridge = make_bridge(store)
    overdue = _bearing(store, int(bridge["id"]))
    result = bearings.bearing_assessment(store, int(overdue["id"]), as_of="2026-01-01")
    assert result["state"] == "overdue"
    assert result["replacement_due_on"] == "2025-06-15"
    assert result["remaining_days"] == -200
    assert result["replacement_cents"] == 3_400_000
    assert result["latest_offset_mm"] is None

    young = _bearing(store, int(bridge["id"]), code="B-2", installed_on="2024-01-01")
    bearings.record_offset(
        store,
        actor=ACTOR,
        bearing_id=int(young["id"]),
        measured_on="2026-01-01",
        offset_mm=30.0,
        rotation_mrad=2.5,
        measured_by="sam",
    )
    alerted = bearings.bearing_assessment(store, int(young["id"]), as_of="2026-01-02")
    assert alerted["state"] == "offset_alert"
    assert alerted["latest_offset_mm"] == 30.0
    assert alerted["latest_rotation_mrad"] == 2.5


def test_replacement_programme_costs_by_year(store: Store) -> None:
    bridge = make_bridge(store)
    _bearing(store, int(bridge["id"]), code="B-OLD", installed_on="2000-06-15")
    _bearing(store, int(bridge["id"]), code="B-MID", installed_on="2010-03-01")
    _bearing(store, int(bridge["id"]), code="B-NEW", installed_on="2024-01-01")
    programme = bearings.replacement_programme(store, as_of="2026-01-01", horizon_years=10)
    assert programme["bearings_due"] == 2
    assert programme["total_cents"] == 2 * 3_400_000
    assert programme["by_year_cents"] == {"2025": 3_400_000, "2035": 3_400_000}
    assert [row["code"] for row in programme["items"]] == ["B-OLD", "B-MID"]


def test_bearing_validation_and_conflicts(store: Store) -> None:
    bridge = make_bridge(store)
    bearing = _bearing(store, int(bridge["id"]))
    with pytest.raises(ConflictError):
        _bearing(store, int(bridge["id"]))
    with pytest.raises(ValidationError):
        bearings.record_offset(
            store,
            actor=ACTOR,
            bearing_id=int(bearing["id"]),
            measured_on="2026-01-01",
            offset_mm=999.0,
            rotation_mrad=0.0,
            measured_by="sam",
        )
    assert [row["code"] for row in bearings.list_bearings(store, int(bridge["id"]))] == ["B-1"]


def test_movement_demand_and_assessment() -> None:
    # Steel 100 m over 40 C: 48 mm, plus 200 microstrain: 20 mm.
    demand = bearings.movement_demand_mm(
        expansion_length_m=100.0,
        material="steel",
        temperature_range_c=40.0,
        shrinkage_microstrain=200.0,
    )
    assert demand == 68.0
    result = bearings.movement_assessment(
        expansion_length_m=100.0,
        material="steel",
        temperature_range_c=40.0,
        movement_capacity_mm=80.0,
        shrinkage_microstrain=200.0,
    )
    assert result["usable_capacity_mm"] == 64.0
    assert result["state"] == "reserve_consumed"


def test_jacking_assessment() -> None:
    result = bearings.jacking_assessment(
        bearing_reaction_kn=4000.0,
        jack_count=4,
        jack_capacity_kn=1500.0,
        lift_mm=25.0,
        plinth_gap_mm=10.0,
    )
    assert result["load_per_jack_kn"] == 1000.0
    assert result["required_jack_capacity_kn"] == 1250.0
    assert result["clearance_mm"] == 15.0
    assert result["state"] == "acceptable"
    weak = bearings.jacking_assessment(
        bearing_reaction_kn=4000.0,
        jack_count=4,
        jack_capacity_kn=1100.0,
        lift_mm=25.0,
        plinth_gap_mm=10.0,
    )
    assert weak["state"] == "jacks_undersized"


def test_elastomeric_shear_strain() -> None:
    result = bearings.elastomeric_assessment(
        movement_mm=35.0,
        rubber_thickness_mm=70.0,
        vertical_load_kn=2000.0,
        plan_area_mm2=200_000.0,
    )
    assert result["shear_strain"] == 0.5
    assert result["compressive_stress_mpa"] == 10.0
    assert result["state"] == "acceptable"
    strained = bearings.elastomeric_assessment(
        movement_mm=60.0,
        rubber_thickness_mm=70.0,
        vertical_load_kn=2000.0,
        plan_area_mm2=200_000.0,
    )
    assert strained["state"] == "shear_strain_exceeded"


def test_pot_bearing_rotation() -> None:
    result = bearings.pot_bearing_rotation_assessment(
        rotation_rad=0.01,
        rotation_capacity_rad=0.02,
        vertical_load_kn=5000.0,
        pot_diameter_mm=800.0,
    )
    assert result["contact_pressure_mpa"] == pytest.approx(9.95, abs=0.05)
    assert result["state"] == "acceptable"


def test_bearing_friction_restraint() -> None:
    # PTFE on stainless: 3% of 5,000 kN is 150 kN restraint.
    free = bearings.bearing_friction_assessment(
        surface_pair="ptfe_stainless",
        vertical_load_kn=5000.0,
        pier_horizontal_capacity_kn=1000.0,
        movement_demand_mm=40.0,
        movement_capacity_mm=60.0,
    )
    assert free["restraint_kn"] == 150.0
    assert free["pier_utilisation"] == 0.15
    assert free["state"] == "bearing_slides_freely"
    seized = bearings.bearing_friction_assessment(
        surface_pair="steel_steel",
        vertical_load_kn=5000.0,
        pier_horizontal_capacity_kn=1000.0,
        movement_demand_mm=40.0,
        movement_capacity_mm=60.0,
    )
    assert seized["restraint_kn"] == 1500.0
    assert seized["state"] == "pier_horizontal_overload"
    bronze = bearings.bearing_friction_assessment(
        surface_pair="bronze_steel",
        vertical_load_kn=5000.0,
        pier_horizontal_capacity_kn=2000.0,
        movement_demand_mm=40.0,
        movement_capacity_mm=60.0,
    )
    assert bronze["state"] == "friction_restraint_high"


def test_bearing_uplift_restraint() -> None:
    # Dead load 5,000 kN against 3,000 + 1,000 kN uplift
    # leaves 1,000 kN of seating margin and no net uplift.
    seated = bearings.bearing_uplift_assessment(
        restraint_detail="cast_in_anchor",
        dead_load_kn=5000.0,
        wind_uplift_kn=3000.0,
        traffic_uplift_kn=1000.0,
        hold_down_capacity_kn=2000.0,
        gap_mm=0.0,
    )
    assert seated["net_uplift_kn"] == 0.0
    assert seated["seating_margin_kn"] == 1000.0
    assert seated["retained_capacity_kn"] == 1800.0
    assert seated["state"] == "bearing_seated"
    # Uplift 6,000 kN against 5,000 dead leaves 1,000 net;
    # a bolted keeper retains 75% of 2,000 = 1,500 kN.
    lifted = bearings.bearing_uplift_assessment(
        restraint_detail="bolted_keeper",
        dead_load_kn=5000.0,
        wind_uplift_kn=4000.0,
        traffic_uplift_kn=2000.0,
        hold_down_capacity_kn=2000.0,
        gap_mm=0.0,
    )
    assert lifted["net_uplift_kn"] == 1000.0
    assert lifted["utilisation"] == pytest.approx(0.6667, abs=0.001)
    assert lifted["state"] == "bearing_seated"
    gap = bearings.bearing_uplift_assessment(
        restraint_detail="bolted_keeper",
        dead_load_kn=5000.0,
        wind_uplift_kn=4000.0,
        traffic_uplift_kn=2000.0,
        hold_down_capacity_kn=2000.0,
        gap_mm=3.0,
    )
    assert gap["state"] == "bearing_lifting_gap_open"
    loose = bearings.bearing_uplift_assessment(
        restraint_detail="loose_keeper",
        dead_load_kn=5000.0,
        wind_uplift_kn=4000.0,
        traffic_uplift_kn=2000.0,
        hold_down_capacity_kn=5000.0,
        gap_mm=0.0,
    )
    assert loose["retained_capacity_kn"] == 2000.0
    assert loose["state"] == "loose_keeper_on_uplift_duty"
    unknown = bearings.bearing_uplift_assessment(
        restraint_detail="glued",
        dead_load_kn=5000.0,
        wind_uplift_kn=1000.0,
        traffic_uplift_kn=0.0,
        hold_down_capacity_kn=2000.0,
        gap_mm=0.0,
    )
    assert unknown["state"] == "restraint_detail_unknown_loose_assumed"
