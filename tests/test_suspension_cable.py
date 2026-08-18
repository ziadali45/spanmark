"""Tests for suspension main cable tension."""

import pytest

from spanmark.errors import ValidationError
from spanmark.suspension_cable import anchorage_demand, main_cable_tension


def test_main_cable_tension() -> None:
    result = main_cable_tension(
        span_m=500.0,
        sag_m=50.0,
        deck_load_kn_per_m=200.0,
        cable_area_mm2=200_000.0,
    )
    assert result["horizontal_component_kn"] == 125_000.0
    assert result["max_tension_kn"] == 134_629.1202
    assert result["state"] == "main_cable_adequate"


def test_anchorage_demand() -> None:
    from spanmark.suspension_cable import anchorage_demand

    result = anchorage_demand(
        cable_tension_kn=100_000.0,
        anchor_angle_deg=25.0,
        anchor_block_mass_t=30_000.0,
    )
    assert result["sliding_factor"] > 1.5
    assert result["state"] == "anchorage_stable"


def test_main_cable_bands() -> None:
    high = main_cable_tension(
        span_m=500.0, sag_m=50.0, deck_load_kn_per_m=200.0, cable_area_mm2=50_000.0
    )
    assert high["capacity_kn"] == 88_500.0
    assert high["state"] == "main_cable_utilisation_high"
    shallow = main_cable_tension(
        span_m=500.0, sag_m=25.0, deck_load_kn_per_m=200.0, cable_area_mm2=1_000_000.0
    )
    assert shallow["sag_span_ratio"] == 0.05
    assert shallow["state"] == "cable_sag_shallow_tension_dominant"


def test_anchorage_bands_and_validation() -> None:
    sliding = anchorage_demand(
        cable_tension_kn=100_000.0, anchor_angle_deg=25.0, anchor_block_mass_t=5_000.0
    )
    assert sliding["state"] == "anchorage_sliding_factor_low"
    uplift = anchorage_demand(
        cable_tension_kn=100_000.0, anchor_angle_deg=80.0, anchor_block_mass_t=15_000.0
    )
    assert uplift["state"] == "anchorage_uplift_factor_low"
    with pytest.raises(ValidationError, match="tension must be positive"):
        anchorage_demand(cable_tension_kn=0.0, anchor_angle_deg=25.0, anchor_block_mass_t=5_000.0)
    with pytest.raises(ValidationError, match=r"angle must be in"):
        anchorage_demand(cable_tension_kn=1.0, anchor_angle_deg=90.0, anchor_block_mass_t=5_000.0)
    with pytest.raises(ValidationError, match="mass must be positive"):
        anchorage_demand(cable_tension_kn=1.0, anchor_angle_deg=25.0, anchor_block_mass_t=0.0)
    with pytest.raises(ValidationError, match=r"friction coefficient must be in"):
        anchorage_demand(
            cable_tension_kn=1.0,
            anchor_angle_deg=25.0,
            anchor_block_mass_t=5_000.0,
            friction_coefficient=0.0,
        )
