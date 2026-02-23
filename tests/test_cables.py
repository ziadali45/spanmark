"""Stay cables: tension drift states and wire-break attention."""

from __future__ import annotations

import pytest

from spanmark import cables
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _cable(store: Store, bridge_id: int, code: str = "S1") -> int:
    row = cables.register_cable(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        plane="double_edge",
        anchor_location="deck chainage 42",
        strand_count=37,
        design_tension_kn=2000.0,
        installed_on="2010-05-01",
        condition=8,
    )
    return int(row["id"])


def _reading(store: Store, cable_id: int, tension: float, broken: int = 0) -> None:
    cables.record_tension(
        store,
        actor=ACTOR,
        cable_id=cable_id,
        measured_on="2026-01-01",
        tension_kn=tension,
        broken_wires=broken,
        measured_by="sam",
    )


def test_tension_deviation_is_signed_and_exact() -> None:
    assert cables.tension_deviation_pct(2000.0, 2200.0) == 10.0
    assert cables.tension_deviation_pct(2000.0, 1700.0) == -15.0
    assert cables.tension_deviation_pct(2000.0, 2000.0) == 0.0


def test_cable_without_reading_is_unmeasured_not_healthy(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    cable_id = _cable(store, bridge_id)
    assessed = cables.cable_assessment(store, cable_id)
    assert assessed["state"] == "no_reading"
    assert assessed["deviation_pct"] is None
    attention = cables.cable_attention(store)
    assert attention["cables_checked"] == 1
    assert attention["needing_attention"] == 1


def test_tension_states_at_tolerance_boundary(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    cable_id = _cable(store, bridge_id)
    _reading(store, cable_id, 2200.0)
    assert cables.cable_assessment(store, cable_id)["state"] == "within_tolerance"
    _reading(store, cable_id, 2202.0)
    assessed = cables.cable_assessment(store, cable_id)
    assert assessed["state"] == "over_tensioned"
    assert assessed["deviation_pct"] == 10.1
    _reading(store, cable_id, 1700.0)
    assert cables.cable_assessment(store, cable_id)["state"] == "under_tensioned"


def test_wire_breaks_outrank_tension_state(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    cable_id = _cable(store, bridge_id)
    _reading(store, cable_id, 2000.0, broken=1)
    assert cables.cable_assessment(store, cable_id)["state"] == "monitor"
    _reading(store, cable_id, 2000.0, broken=3)
    assessed = cables.cable_assessment(store, cable_id)
    assert assessed["state"] == "wire_breaks"
    assert assessed["broken_wires"] == 3


def test_duplicate_code_and_bad_plane_refused(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    _cable(store, bridge_id)
    with pytest.raises(ConflictError, match="cable code S1 already exists on bridge"):
        _cable(store, bridge_id)
    with pytest.raises(ValidationError, match="plane must be one of"):
        cables.register_cable(
            store,
            actor=ACTOR,
            bridge_id=bridge_id,
            code="S2",
            plane="diagonal",
            anchor_location="deck",
            strand_count=10,
            design_tension_kn=1000.0,
            installed_on="2010-05-01",
            condition=8,
        )


def test_replaced_cable_leaves_attention_and_refuses_readings(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    cable_id = _cable(store, bridge_id)
    _reading(store, cable_id, 2600.0)
    assert cables.cable_attention(store)["needing_attention"] == 1
    cables.transition_cable(store, actor=ACTOR, cable_id=cable_id, status="replaced")
    attention = cables.cable_attention(store)
    assert attention["cables_checked"] == 0
    assert attention["needing_attention"] == 0
    with pytest.raises(ValidationError, match="stay cable is replaced, not in service"):
        _reading(store, cable_id, 2000.0)
    assert [row["code"] for row in cables.list_cables(store, bridge_id)] == ["S1"]


def test_fan_summary_totals_by_plane_and_worst_deviation(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    first = _cable(store, bridge_id, "S1")
    second = _cable(store, bridge_id, "S2")
    _cable(store, bridge_id, "S3")
    _reading(store, first, 2600.0)
    _reading(store, second, 1900.0)
    summary = cables.fan_summary(store, bridge_id)
    assert summary["cables_in_service"] == 3
    assert summary["unmeasured_cables"] == 1
    assert summary["states"] == {"over_tensioned": 1, "within_tolerance": 1, "no_reading": 1}
    assert summary["planes"] == [
        {
            "plane": "double_edge",
            "cables": 3,
            "design_tension_kn": 6000.0,
            "measured_tension_kn": 4500.0,
            "measured_cables": 2,
        }
    ]
    worst = summary["worst_deviation"]
    assert worst["code"] == "S1"
    assert worst["deviation_pct"] == 30.0


def test_taut_string_frequency_round_trip() -> None:
    # sqrt(4000000/40) / 200 = 1.5811 Hz for 4000 kN, 100 m, 40 kg/m.
    frequency = cables.fundamental_frequency_hz(
        tension_kn=4000.0, length_m=100.0, mass_per_m_kg=40.0
    )
    assert frequency == pytest.approx(1.5811, abs=0.001)
    tension = cables.tension_from_frequency_kn(
        frequency_hz=frequency, length_m=100.0, mass_per_m_kg=40.0
    )
    assert tension == pytest.approx(4000.0, abs=1.0)


def test_cable_vibration_screening() -> None:
    # 40 kg/m, decrement 0.01, 0.2 m diameter: scruton 8.16.
    scruton = cables.cable_scruton_number(mass_per_m_kg=40.0, log_decrement=0.01, diameter_m=0.2)
    assert scruton == pytest.approx(8.16, abs=0.05)
    bare = cables.vibration_assessment(
        mass_per_m_kg=40.0, log_decrement=0.01, diameter_m=0.2, has_damper=False
    )
    assert bare["state"] == "vibration_susceptible"
    damped = cables.vibration_assessment(
        mass_per_m_kg=40.0, log_decrement=0.01, diameter_m=0.2, has_damper=True
    )
    assert damped["state"] == "damper_required_and_fitted"


def test_socket_corrosion_section_loss() -> None:
    # Sealed grease cap for 20 years: 0.04 mm depth on 7 mm
    # wire is about 2.3% section loss, no breaks.
    sound = cables.socket_corrosion_assessment(
        socket_protection="sealed_grease_cap",
        years_since_sealed=20.0,
        wire_diameter_mm=7.0,
        broken_wires=0,
        total_wires=100,
        tension_utilisation=0.45,
    )
    assert sound["corrosion_depth_mm"] == 0.04
    assert sound["section_loss_share"] == pytest.approx(0.023, abs=0.002)
    assert sound["state"] == "socket_protection_holding"
    # Unprotected 30 years: 0.9 mm depth, heavy loss, breaks.
    rotten = cables.socket_corrosion_assessment(
        socket_protection="unprotected",
        years_since_sealed=30.0,
        wire_diameter_mm=7.0,
        broken_wires=5,
        total_wires=100,
        tension_utilisation=0.45,
    )
    assert rotten["corrosion_depth_mm"] == 0.9
    assert rotten["section_loss_share"] > 0.4
    assert rotten["state"] == "wire_breaks_clustering"
    overloaded = cables.socket_corrosion_assessment(
        socket_protection="painted_only",
        years_since_sealed=25.0,
        wire_diameter_mm=5.0,
        broken_wires=2,
        total_wires=50,
        tension_utilisation=0.85,
    )
    assert overloaded["effective_utilisation"] >= 1.0
    assert overloaded["state"] == "remaining_section_overloaded"


def test_cross_tie_network() -> None:
    # A full net gains 55% frequency: 0.8 Hz becomes
    # 1.24 Hz and 300 mm amplitude falls by 1.55 squared
    # to about 125 mm.
    net = cables.cross_tie_assessment(
        tie_arrangement="full_net",
        cable_length_m=200.0,
        tie_spacing_m=40.0,
        fundamental_frequency_hz=0.8,
        amplitude_mm=300.0,
        allowable_amplitude_mm=200.0,
        tie_force_capacity_kn=500.0,
        tie_force_demand_kn=200.0,
    )
    assert net["tied_frequency_hz"] == pytest.approx(1.24, abs=0.001)
    assert net["tied_amplitude_mm"] == pytest.approx(124.87, abs=0.5)
    assert net["spacing_share"] == 0.2
    assert net["state"] == "cross_ties_effective"
    sparse = cables.cross_tie_assessment(
        tie_arrangement="single_tie",
        cable_length_m=200.0,
        tie_spacing_m=100.0,
        fundamental_frequency_hz=0.8,
        amplitude_mm=300.0,
        allowable_amplitude_mm=200.0,
        tie_force_capacity_kn=500.0,
        tie_force_demand_kn=200.0,
    )
    assert sparse["spacing_share"] == 0.5
    assert sparse["state"] == "free_segment_too_long"
    overloaded = cables.cross_tie_assessment(
        tie_arrangement="double_tie",
        cable_length_m=200.0,
        tie_spacing_m=40.0,
        fundamental_frequency_hz=0.8,
        amplitude_mm=300.0,
        allowable_amplitude_mm=200.0,
        tie_force_capacity_kn=150.0,
        tie_force_demand_kn=200.0,
    )
    assert overloaded["tie_utilisation"] == pytest.approx(1.3333, abs=0.001)
    assert overloaded["state"] == "tie_clamp_overloaded"
    unknown = cables.cross_tie_assessment(
        tie_arrangement="rope",
        cable_length_m=200.0,
        tie_spacing_m=40.0,
        fundamental_frequency_hz=0.8,
        amplitude_mm=100.0,
        allowable_amplitude_mm=200.0,
        tie_force_capacity_kn=500.0,
        tie_force_demand_kn=100.0,
    )
    assert unknown["state"] == "tie_arrangement_unknown_rigid_assumed"
