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
