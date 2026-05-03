"""Tests for extradosed stay stress range."""

from spanmark.extradosed import stay_stress_range


def test_stay_stress_range() -> None:
    result = stay_stress_range(
        live_load_stay_force_kn=400.0,
        stay_area_mm2=10_000.0,
        dead_load_stay_force_kn=6000.0,
    )
    assert result["stress_range_mpa"] == 40.0
    assert result["max_stress_mpa"] == 640.0
    assert result["state"] == "stay_range_extradosed_detail_ok"


def test_tower_height_ratio() -> None:
    from spanmark.extradosed import tower_height_ratio

    result = tower_height_ratio(
        tower_height_above_deck_m=18.0,
        main_span_m=180.0,
        stay_angle_deg=17.0,
    )
    assert result["height_span_ratio"] == 0.1
    assert result["state"] == "geometry_extradosed"
