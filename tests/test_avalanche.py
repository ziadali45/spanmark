from __future__ import annotations

import pytest

from spanmark import avalanche


def test_release_volume_and_powder_pressure() -> None:
    assert avalanche.release_volume_m3(
        slab_area_m2=20_000.0, slab_depth_m=1.0, entrainment_share=0.5
    ) == pytest.approx(30_000.0)
    assert avalanche.release_volume_m3(
        slab_area_m2=2_000.0, slab_depth_m=0.5, entrainment_share=0.0
    ) == pytest.approx(1_000.0)
    assert avalanche.powder_pressure_kpa(front_speed_m_s=30.0) == pytest.approx(4.5)
    assert avalanche.powder_pressure_kpa(front_speed_m_s=10.0) == pytest.approx(0.5)


def test_avalanche_assessment_states() -> None:
    buried = avalanche.avalanche_assessment(
        slab_area_m2=20_000.0,
        slab_depth_m=1.0,
        entrainment_share=0.5,
        vertical_drop_m=400.0,
        distance_to_road_m=900.0,
        front_speed_m_s=30.0,
        deposit_depth_capacity_m=1.0,
    )
    assert buried["state"] == "road_buried"
    assert buried["runout_m"] == pytest.approx(1_000.0)
    assert buried["deposit_depth_m"] == pytest.approx(15.0)
    powder = avalanche.avalanche_assessment(
        slab_area_m2=20_000.0,
        slab_depth_m=1.0,
        entrainment_share=0.5,
        vertical_drop_m=300.0,
        distance_to_road_m=900.0,
        front_speed_m_s=30.0,
        deposit_depth_capacity_m=1.0,
    )
    assert powder["state"] == "powder_reaches_road"
    assert powder["runout_margin_m"] == pytest.approx(150.0)
    clear = avalanche.avalanche_assessment(
        slab_area_m2=2_000.0,
        slab_depth_m=0.5,
        entrainment_share=0.0,
        vertical_drop_m=100.0,
        distance_to_road_m=900.0,
        front_speed_m_s=10.0,
        deposit_depth_capacity_m=1.0,
    )
    assert clear["state"] == "path_clear_of_road"
    assert clear["alpha_angle_deg"] == pytest.approx(21.8)
