"""Tests for external prestressing."""

from spanmark.external_prestress import anchor_block_bursting, strengthening_moment


def test_strengthening_moment() -> None:
    result = strengthening_moment(
        tendon_force_kn=4000.0,
        eccentricity_m=0.8,
        existing_moment_capacity_knm=8000.0,
        deviator_spacing_m=10.0,
        span_m=40.0,
    )
    assert result["added_moment_knm"] == 3200.0
    assert result["deviators_required"] == 4


def test_anchor_block_bursting() -> None:
    result = anchor_block_bursting(
        tendon_force_kn=4000.0,
        block_width_mm=800.0,
        block_height_mm=800.0,
        concrete_strength_mpa=50.0,
    )
    assert result["bursting_force_kn"] == 1000.0
    assert result["state"] == "anchor_block_adequate"
