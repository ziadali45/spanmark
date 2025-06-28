from __future__ import annotations

import pytest

from spanmark import root_intrusion as roots


def test_remaining_bore_falls_with_root_of_free_area() -> None:
    bore = roots.remaining_bore_mm(pipe_diameter_mm=300.0, root_occupancy_share=0.25)
    assert bore == pytest.approx(259.81)
    half = roots.remaining_bore_mm(pipe_diameter_mm=300.0, root_occupancy_share=0.5)
    assert half == pytest.approx(212.13)


def test_flow_share_taxes_area_radius_and_roughness() -> None:
    assert roots.flow_share(root_occupancy_share=0.0) == pytest.approx(1.0)
    assert roots.flow_share(root_occupancy_share=0.25) == pytest.approx(0.4409)
    assert roots.flow_share(root_occupancy_share=0.5) == pytest.approx(0.1898)


def test_root_intrusion_assessment_states() -> None:
    adequate = roots.root_intrusion_assessment(
        pipe_diameter_mm=300.0, root_occupancy_share=0.1, design_flow_l_s=80.0
    )
    assert adequate["state"] == "drainage_adequate"
    assert adequate["remaining_flow_l_s"] == pytest.approx(57.06)
    cut = roots.root_intrusion_assessment(
        pipe_diameter_mm=300.0, root_occupancy_share=0.3, design_flow_l_s=80.0
    )
    assert cut["state"] == "cut_roots_and_seal_joints"
    reline = roots.root_intrusion_assessment(
        pipe_diameter_mm=300.0, root_occupancy_share=0.5, design_flow_l_s=80.0
    )
    assert reline["state"] == "reline_pipe"
    assert reline["free_area_mm2"] == pytest.approx(35_342.24)
