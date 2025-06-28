from __future__ import annotations

import pytest

from spanmark import frost


def test_frost_depth_and_heave() -> None:
    assert frost.frost_depth_m(freezing_index_degree_days=1000.0) == pytest.approx(1.423, abs=0.01)
    silt = frost.heave_assessment(
        freezing_index_degree_days=1000.0,
        soil="silt",
        susceptible_layer_m=2.0,
        slab_length_m=6.0,
        groundwater_depth_m=1.5,
    )
    assert silt["state"] == "heave_severe"
    gravel = frost.heave_assessment(
        freezing_index_degree_days=1000.0,
        soil="gravel",
        susceptible_layer_m=2.0,
        slab_length_m=6.0,
        groundwater_depth_m=1.5,
    )
    assert gravel["state"] == "heave_acceptable"


def test_thaw_weakening_states() -> None:
    drained = frost.thaw_assessment(
        heave_mm=40.0, thaw_rate_mm_day=10.0, drainage_capacity_mm_day=12.0, subgrade_cbr_dry=8.0
    )
    assert drained["state"] == "thaw_drained"
    assert drained["wet_cbr"] == pytest.approx(8.0)
    saturated = frost.thaw_assessment(
        heave_mm=40.0, thaw_rate_mm_day=20.0, drainage_capacity_mm_day=2.0, subgrade_cbr_dry=6.0
    )
    assert saturated["state"] == "subgrade_failed"


def test_insulation_reduces_residual_heave() -> None:
    bare = frost.insulation_assessment(
        freezing_index_degree_days=1000.0,
        soil="silt",
        susceptible_layer_m=2.0,
        groundwater_depth_m=1.5,
        insulation_r_value=0.0,
    )
    insulated = frost.insulation_assessment(
        freezing_index_degree_days=1000.0,
        soil="silt",
        susceptible_layer_m=2.0,
        groundwater_depth_m=1.5,
        insulation_r_value=5.0,
    )
    assert bare["state"] == "insulation_insufficient"
    assert insulated["residual_heave_mm"] < bare["residual_heave_mm"]
    assert insulated["insulated_frost_depth_m"] < insulated["bare_frost_depth_m"]
