from __future__ import annotations

import pytest

from spanmark import debris
from spanmark.errors import ValidationError


def test_raft_drag_follows_velocity_squared() -> None:
    slow = debris.raft_drag_kn(raft_width_m=10.0, submerged_depth_m=2.0, flow_velocity_m_s=1.0)
    fast = debris.raft_drag_kn(raft_width_m=10.0, submerged_depth_m=2.0, flow_velocity_m_s=2.0)
    assert slow == pytest.approx(14.0)
    assert fast == pytest.approx(56.0)


def test_blockage_assessment_states() -> None:
    calm = debris.blockage_assessment(
        waterway_width_m=100.0,
        pier_width_m=3.0,
        raft_width_m=2.0,
        submerged_depth_m=2.0,
        flow_velocity_m_s=1.0,
        pier_drag_capacity_kn=500.0,
    )
    assert calm["state"] == "blockage_acceptable"
    assert calm["blockage_share"] == pytest.approx(0.05)
    severe = debris.blockage_assessment(
        waterway_width_m=40.0,
        pier_width_m=3.0,
        raft_width_m=10.0,
        submerged_depth_m=3.0,
        flow_velocity_m_s=3.0,
        pier_drag_capacity_kn=5_000.0,
    )
    assert severe["state"] == "blockage_severe"
    assert severe["afflux_m"] > 0
    with pytest.raises(ValidationError):
        debris.blockage_assessment(
            waterway_width_m=5.0,
            pier_width_m=6.0,
            raft_width_m=0.0,
            submerged_depth_m=1.0,
            flow_velocity_m_s=1.0,
            pier_drag_capacity_kn=100.0,
        )


def test_clearance_assessment_states() -> None:
    adequate = debris.clearance_assessment(
        raft_top_m=4.0, soffit_m=7.0, water_level_m=3.5, forecast_rise_m=1.0
    )
    assert adequate["state"] == "raft_clearance_adequate"
    assert adequate["forecast_freeboard_m"] == pytest.approx(2.0)
    striking = debris.clearance_assessment(
        raft_top_m=6.5, soffit_m=7.0, water_level_m=6.0, forecast_rise_m=1.0
    )
    assert striking["state"] == "raft_strikes_deck"


def test_removal_assessment_methods() -> None:
    feasible = debris.removal_assessment(
        raft_width_m=5.0,
        raft_length_m=8.0,
        submerged_depth_m=1.0,
        flow_velocity_m_s=1.0,
        crane_capacity_kn=1_000.0,
        winch_capacity_kn=100.0,
    )
    assert feasible["state"] == "removal_feasible"
    heavy = debris.removal_assessment(
        raft_width_m=10.0,
        raft_length_m=20.0,
        submerged_depth_m=2.0,
        flow_velocity_m_s=3.0,
        crane_capacity_kn=500.0,
        winch_capacity_kn=50.0,
    )
    assert heavy["state"] == "removal_plant_insufficient"
