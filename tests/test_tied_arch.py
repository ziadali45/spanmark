"""Tests for tied arch tie elongation."""

from spanmark.tied_arch import tie_elongation


def test_tie_elongation() -> None:
    result = tie_elongation(
        tie_force_kn=20_000.0,
        tie_length_m=100.0,
        tie_area_mm2=100_000.0,
    )
    assert result["tie_stress_mpa"] == 200.0
    assert result["elongation_mm"] == 100.0
    assert result["state"] == "tie_ordinary"


def test_rib_out_of_plane_buckling() -> None:
    from spanmark.tied_arch import rib_out_of_plane_buckling

    result = rib_out_of_plane_buckling(
        rib_length_m=120.0,
        rib_inertia_m4=0.2,
        axial_force_kn=25_000.0,
        bracing_spacing_m=15.0,
    )
    assert result["bracing_points"] == 9
    assert result["utilisation"] > 0.0
